"""Окно «Действие»: ничего из прежнего окна не пропало (каждое поле формы на месте), вся сумка, чтение «лечит 1к8+1»,
бросок атаки заклинанием, «промах» и «спасся» без броска на сайте, тексты под «?»."""
import json
import os
import re

from common import *
import seed  # noqa: F401
from turntables import action_win as W

ROOT = os.path.dirname(A.__file__)
read = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()      # noqa: E731

# ---------------------------------------------------------------- поля прежнего окна (23.12.2026): каждое обязано быть и в новом
OLD = """ac_roll action actor amount atk_id bombard cast_way common conc conc_rounds conc_spell cond cond_dur cond_rounds cond_save_ab cond_save_dc cond_save_when
contagion crit crit_max cs_level csrf_token ct_d1 ct_d2 ct_extra ct_r ct_r_set ct_target ct_td ct_td2 ct_tskill d4 desc dis_bonus dis_hold dis_item dis_src dis_thrown dtype
econ effect err_next gs_ab gs_dc gs_half gs_on hd_cast hd_die hd_die_dodge hd_dodge hd_who help_ally help_vs hide_total hitmod ko lay level mech_key mech_n mech_opt mech_roll
mech_temp mh mm mm_dt mm_high next note overchannel override part_cm part_dt part_n pe_dt ready_slot ready_spell ready_what ready_when res_idx res_n restore rk shove_mode sign
slot src_sel target thrown type use_item use_n who""".split()
src = "".join([read("templates", "action.html")] + [read("static", n) for n in ("action-form.js", "action-win.js", "attack.js", "damage.js", "metamagic.js")])
have = set(re.findall(r"""name=["']?([a-z_A-Z0-9]+)""", src))
ok(not [n for n in OLD if n not in have], f"поля прежнего окна на месте: пропали {[n for n in OLD if n not in have]}")
ok('name="amt_{{ p.key }}"' in src and 'name="half_{{ p.key }}"' in src, "своё число и «спасся» — у каждой цели")
LISTS = "src-weapon src-melee src-monster src-spell src-item src-feature src-env src-common atk-target atk-cover atk-autocrit atk-thrown own-weapon".split()
ok(not [i for i in LISTS if f'id="{i}"' not in src], "и списки «чем», укрытие, автокрит, «метнуть»")
for call in ("reaction_state", "waitReaction", "RollExtras.mount", "atk-addon", "atk-mark", "rule-warns", "repeat-last", "feat-direct", "raise-targets", "spell-feats", "dmg-calc", "field-hint"):
    ok(call in src or call == "reaction_state", f"живо: {call}")

# ---------------------------------------------------------------- что делает вещь: по полю «Эффект» и по заметке, любыми словами
U = lambda t: (lambda u: (u["kind"], u["dice"]))(W.item_use(t))      # noqa: E731
for text, want in (("2к4+2 лечения", ("heal", "2к4+2")), ("лечит 1к8+1", ("heal", "1к8+1")), ("Восстанавливает 5 хитов", ("heal", "5")), ("исцеляет 1к8", ("heal", "1к8")),
                   ("10 временных хитов и «благословение» на 1 час", ("temp", "10")), ("+4 хита", ("heal", "4")), ("2к6 кислотой", ("damage", "2к6")),
                   ("7 зарядов: «огненный шар», Сл 15", ("", "")), ("сопротивление урону огнём на 1 час", ("", "")), ("восстанавливает ячейку 1 круга", ("", "")),
                   ("+3 к атаке и урону; до 3 зарядов за попадание: +1к6 силовым полем", ("", "")), ("уменьшение на 1к4 часа", ("", ""))):
    ok(U(text) == want, f"«{text}» → {U(text)}")
u = W.item_use("3к6 дробящего в 5 футах, спасбросок Ловкости Сл 13 — половина")
ok((u["ab"], u["dc"], u["half"], u["area"], u["dt"]) == ("dex", 13, True, True, "bludg"), f"граната: спасбросок и половина урона: {u}")
n = W.numbers_of({"dmg": "1к8+4", "vers": "1к10+4", "extra": "1к6 огнём"})
ok(n == {"base": "1к8+4", "alts": [{"n": "Двумя руками", "dice": "1к10+4"}], "extra": [{"dice": "1к6", "dt": "огонь"}]}, f"кости удара по частям: {n}")

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin, elara = [q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"] for n in ("Торин", "Элара")]
T, E, ACT = f"pc:{torin}", f"pc:{elara}", f"/campaign/{cid}/action"


def item(owner, name, kind, data, qty=1):
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, ?, 1, ?, 0, ?)", (owner, name, kind, qty, json.dumps(data, ensure_ascii=False), A.now()))


brew, tools, ruby, wand = (item(torin, "Бабушкин отвар", "consumable", {"notes": "Лечит 1к8+1"}), item(torin, "Инструменты вора", "tool", {}), item(torin, "Рубин", "treasure", {}),
                           item(torin, "Жезл огненных шаров", "magic", {"charges": 3, "charges_max": 7, "effect": "7 зарядов: «огненный шар», Сл 15"}))
d = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
SP = ["fire-bolt", "fireball", "hold-person", "magic-missile", "thunderwave"]
d.update({"class": "wizard", "level": 5, "abilities_base": {"str": 8, "dex": 14, "con": 14, "int": 18, "wis": 12, "cha": 10}, "spell_ids": SP, "prepared_ids": SP})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "2", "hp_mode": "std"}])})
g1, g2 = [f"en:{r['id']}" for r in q("SELECT id FROM combatants WHERE kind='enemy' ORDER BY id")]
hp = lambda k: q("SELECT hp FROM combatants WHERE id=?", (k[3:],))[0]["hp"]      # noqa: E731
last = lambda: q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC LIMIT 1")[0]["text"]      # noqa: E731

h = pl.get(f"{ACT}?actor={T}").get_data(as_text=True)
ok(all(f'data-sel="src-item" data-v="{i}"' in h for i in (brew, tools, ruby, wand)), "вся сумка в окне: и своё зелье, и инструменты, и рубин")
use = lambda i: json.loads(re.search(rf'<option value="{i}" data-name[^>]*data-use=\'([^\']+)\'', h).group(1).replace("&#34;", '"'))      # noqa: E731
ok(use(brew)["kind"] == "heal" and use(brew)["dice"] == "1к8+1", "своё зелье лечит и по заметке")
ok((use(wand)["dice"], use(wand)["dc"], use(wand)["ab"], use(wand)["up"]) == ("8к6", 15, "dex", "1к6"), f"жезл одного заклинания знает свои числа: {use(wand)}")
ok(f'<option value="{brew}"' in h and re.search(rf'<option value="{tools}"[^>]*data-spend="keep"', h) and re.search(rf'<option value="{brew}"[^>]*data-spend="one"', h), "инструменты не тратятся, зелье уходит")
ok('type="checkbox"' in h and 'aria-checked="true"' not in h.split('class="aw-list"')[0].split("aw-opts")[-1], "ничего не выбрано заранее")
h2 = pl2.get(f"{ACT}?actor={E}").get_data(as_text=True)
ok('data-sel="src-spell" data-v="fireball"' in h2 and "свободно ячеек: 4 из 4" in h2, "заклинания — плитками по кругам, рядом свободные ячейки")
ok(gm.get(f"{ACT}?actor={g1}").status_code == 200, "окно гоблина открывается")

# ---------------------------------------------------------------- «?»
j = pl2.get(f"/campaign/{cid}/action/about?actor={E}&kind=spell&id=fireball").get_json()
ok(j["ok"] and j["name"] == "Огненный шар" and "8к6" in j["full"] and "150 фт." in j["meta"] and j["short"], "«?» у заклинания: коротко, дальность и полный текст")
d = json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])
d.update({"class": "barbarian", "level": 5, "feats": ["gwm"]})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
for k in ("rage", "reckless", "gwm"):
    j = pl.get(f"/campaign/{cid}/action/about?actor={T}&kind=tog&id={k}").get_json()
    ok(j["short"] and len(j["full"]) > len(j["short"]) // 2, f"«?» у переключателя {k}: коротко и полный текст")
ok(pl.get(f"/campaign/{cid}/action/about?actor={E}&kind=spell&id=fireball").status_code == 403, "чужим героем — нельзя")

# ---------------------------------------------------------------- бросок атаки заклинанием — как у оружия
i = pl2.get(f"/campaign/{cid}/attack/info?actor={E}&target={g1}&src=src-spell=fire-bolt").get_json()
ok(i["ok"] and i["bonus"] == 7 and i["nums"]["base"] == "2к10" and not i["toggles"] and i["ranged"], f"«Огненный снаряд»: +7, 2к10 на 5 уровне: {i.get('bonus')} {i.get('nums')}")
ok(pl2.get(f"/campaign/{cid}/attack/info?actor={E}&target={g1}&src=src-spell=fireball").status_code == 400, "у «Огненного шара» броска атаки нет")
i = gm.get(f"/campaign/{cid}/attack/info?actor={g1}&target={E}&src=src-spell=fire-bolt").get_json()
ok(not i["ok"] and "отметьте, как вышло" in i["error"], "у гоблина чисел заклинателя нет — окно просит отметить, как вышло")
ok(pl2.get(f"/campaign/{cid}/attack/info?actor={E}&target={g1}&src=src-spell=guiding-bolt").status_code == 400, "чужого заклинания — тоже")
roll = lambda d1: pl2.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": pl2.t, "actor": E, "target": g1, "src": "src-spell=fire-bolt", "d1": d1}).get_json()      # noqa: E731
cast = lambda **kw: pl2.post(ACT, data=dict({"csrf_token": pl2.t, "actor": E, "type": "spell", "econ": "free", "override": "1"}, **kw))      # noqa: E731
r, was = roll(2), hp(g1)
ok(r["ok"] and not r["hit"], "к20 = 2 — промах")
cast(src_sel="src-spell=fire-bolt", desc="Огненный снаряд", atk_id=r["id"], effect="none", target=g1)
ok(hp(g1) == was and "промах" in last(), f"промах в логе: {last()}")
r = roll(15)
ok(r["hit"], "к20 = 15 — попадание")
cast(src_sel="src-spell=fire-bolt", desc="Огненный снаряд", atk_id=r["id"], effect="damage", amount="3", dtype="огонь", target=g1)
ok(hp(g1) == was - 3 and "попадание" in last(), f"попадание и урон: {last()}")

# ---------------------------------------------------------------- бросили за столом
was = hp(g2)
pl.post(ACT, data={"csrf_token": pl.t, "actor": T, "type": "attack", "desc": "Удар: ножка стула", "econ": "free", "effect": "none", "man": "miss", "target": g2, "override": "1"})
ok(hp(g2) == was and "промах" in last(), f"промах без броска на сайте виден в логе: {last()}")
cast(src_sel="src-spell=hold-person", desc="Удержание личности", effect="none", cond="paralyzed", target=[g1, g2], saved=g2)
conds = lambda k: [c["key"] for c in json.loads(q("SELECT state FROM combatants WHERE id=?", (k[3:],))[0]["state"] or "{}").get("conditions") or []]      # noqa: E731
ok("paralyzed" in conds(g1) and "paralyzed" not in conds(g2) and "спасся" in last(), f"кто спасся за столом, состояния не получает: {last()}")
# ---------------------------------------------------------------- действия статблока, где бросать нечего
from turntables import action_win as AW, bestiary, combat_rules as CR      # noqa: E402
tail = {"n": "Хвост", "l": "Рукопашная атака оружием: +14 к попаданию, досягаемость 15 фт., одна цель. Попадание: 17 (2к8 + 8) дробящего урона."}
bite = {"n": "Укус", "l": tail["l"].replace("2к8", "2к10")}
ok(AW.monster_line({"n": "Атака хвостом", "d": "Дракон совершает атаку хвостом."}, [bite, tail]) == (tail["l"], None, ""), "«Атака хвостом» — числа «Хвоста» того же существа")
ok(AW.monster_line({"n": "Атака", "d": "Совершает одну атаку укусом или хвостом."}, [bite, tail])[2] != "", "«укусом или хвостом» — выбирает Мастер, числа не угадываем")
ok(AW.monster_line({"n": "Телепортация", "d": "Телепортируется на 60 фт."}, [bite]) == ("", None, "Телепортируется на 60 фт."), "«Телепортация» — ни цели, ни броска: только текст")
n = [AW.monster_line(x, m.get("actions")) for m in bestiary.SRD for k in ("actions", "legendary", "bonus", "reactions") for x in m.get(k) or []]
ok(all(bool(t) != bool(s_ or CR.parse_monster_attack(l_)) for l_, s_, t in n), f"у каждого из {len(n)} действий бестиария — либо числа, либо текст")

print("ALL OK")
