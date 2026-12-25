"""Грузоподъёмность героя — одно число на листе (RK-01). Книга игрока, гл. 7 «Размер и Сила»: за размер больше Среднего — вдвое;
особенность расы «для грузоподъёмности вы считаетесь на размер больше» даёт то же. Блок «Тело» это знал, а «Снаряжение» считало
Сила × 15 всегда: у багбира с Силой 18 в «Теле» стояло 540 фнт., в «Снаряжении» — «можно нести 270» и ложный «Перегруз».
Число даёт одна функция, turntables/inventory.py: carry_boost."""
import html as H
import json
import re

from common import *
import seed

from turntables import dnd_data as D
from turntables import explore_plus as EX
from turntables import inventory as I

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = seed.cid

# ---------------------------------------------------------------- правило: у кого вдвое и почему
race = lambda rid: {"race": D.RACES_BY_ID[rid]}
for rid, why in (("bugbear", "«Мощное телосложение»"), ("firbolg", "«Мощное телосложение»"), ("orc", "«Мощное телосложение»"), ("goliath", "«Сильные руки»"),
                 ("goliath-mpmm", "«Маленький великан»"), ("loxodon", "«Крупное телосложение»"), ("giff", "«Сила бегемота»"),
                 ("centaur", "«Лошадиное телосложение»"), ("drevan", "большой размер")):
    ok(I.carry_boost(race(rid)) == (2, why), f"{D.RACES_BY_ID[rid]['name']}: вдвое, {why} — {I.carry_boost(race(rid))}")
for rid in ("human", "dwarf", "elf", "halfling", "ratfolk"):
    ok(I.carry_boost(race(rid)) == (1, ""), f"{D.RACES_BY_ID[rid]['name']}: как обычно («проходит мимо тех, кто на размер больше» — не о весе)")
recs = [rec for r in D.RACES for rec in [r] + list(r.get("subraces") or [])]
seen = {I._big_build(rec) for rec in recs} - {""}
ok(seen == {"Мощное телосложение", "Сильные руки", "Маленький великан", "Крупное телосложение", "Сила бегемота", "Лошадиное телосложение"},
   f"особенность «на размер больше» в справочнике рас называется так: {sorted(seen)}")
said = {t[0] for rec in recs for t in rec.get("traits") or [] if "размер больше" in t[1] and ("рузоподъёмност" in t[1] or "нести" in t[1])}
ok(said == seen, f"и узнаётся у каждой расы, где о ней сказано: {sorted(said ^ seen)}")
sub = next((r, s) for r in D.RACES for s in r.get("subraces") or [] if I._big_build(s) and not I._big_build(r))
ok(I.carry_boost({"race": sub[0], "subrace": sub[1]})[0] == 2 and I.carry_boost({"race": sub[0]})[0] == 1,
   f"особенность у разновидности ({sub[1]['name']}) считается, у самой расы без неё — нет")
copy = {"size": "Средний", "traits": [["Тёмное зрение", "60 футов."], ["Могучая спина", "Носит за двоих."]], "trait_src": ["Тёмное зрение", "Мощное телосложение"]}
ok(I.carry_boost({"race": copy}) == (2, "«Могучая спина»"), "копия расы переименовала и переписала особенность — правило осталось, название нынешнее")
ok(I.carry_boost({"race": dict(copy, traits=copy["traits"][:1], trait_src=copy["trait_src"][:1])}) == (1, ""), "удалила — правила нет")
own = {"size": "Средний", "traits": [["Горб", "При определении грузоподъёмности вы считаетесь существом на один размер больше."]]}
ok(I.carry_boost({"race": own}) == (2, "«Горб»"), "своя раса из мастерской с такими словами в особенности — тоже вдвое")

# ---------------------------------------------------------------- лист: «Тело» и «Снаряжение» показывают одно и то же
x("UPDATE campaigns SET weight_show = 1, weight_warn = 1 WHERE id = ?", (cid,))
AB = {"str": 16, "dex": 12, "con": 14, "int": 10, "wis": 10, "cha": 8}
hero = {rid: seed.char("Герой " + rid, seed.uid["pl"], {"race": rid, "class": "fighter", "abilities_base": AB}) for rid in ("bugbear", "goliath", "human")}
for chid in hero.values():
    x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Мешок руды', 'gear', 1, 300, '{}', 0, ?)", (chid, A.now()))


def sheet(chid):
    with A.app.test_request_context():
        from flask import session
        session["user_id"] = seed.uid["gm"]
        ch = A.get_character(chid)
        body = {n: (v, e) for n, v, e in EX.body_numbers(ch["calc"])}
        return next(a["score"] for a in ch["calc"]["abilities"] if a["id"] == "str"), body, A.inventory_view(ch, True)


words = lambda page: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", page)))
for rid, more in (("bugbear", 2), ("goliath", 2), ("human", 1)):
    st, body, inv = sheet(hero[rid])
    ok(inv["carry"] == st * 15 * more and body["Грузоподъёмность"][0] == f"{inv['carry']} фнт.",
       f"{rid}, Сила {st}: в «Снаряжении» можно нести {inv['carry']}, в «Теле» {body['Грузоподъёмность'][0]}")
    ok(bool(inv["overload"]) == (300 > st * 15 * more), f"{rid}: мешок в 300 фнт. — перегруз {bool(inv['overload'])}")
    ok(inv["carry_how"] == "Сила × 15" + (" × 2" if more > 1 else ""), f"{rid}: как получилось — {inv['carry_how']}")
st, body, inv = sheet(hero["bugbear"])
page = pl.get(f"/character/{hero['bugbear']}").get_data(as_text=True)
ok("Перегруз: герой несёт" not in page and "можно нести" in page and str(st * 30) in words(page.split("можно нести")[1][:400]),
   f"лист багбира: перегруза нет, «можно нести {st * 30}»")
how = json.dumps(body["Грузоподъёмность"][1], ensure_ascii=False)
ok("×2: «Мощное телосложение»" in how and str(st * 15) in how, f"пояснение к числу в «Теле» называет особенность: {how[:200]}")
page = pl.get(f"/character/{hero['human']}").get_data(as_text=True)
ok("Перегруз: герой несёт" in page and "(Сила × 15)" in words(page), "лист человека: перегруз есть, в скобках «Сила × 15»")
x("UPDATE items SET weight = 600 WHERE owner_id = ?", (hero["bugbear"],))
page = words(pl.get(f"/character/{hero['bugbear']}").get_data(as_text=True))
ok("Перегруз: герой несёт" in page and "(Сила × 15 × 2)" in page, "багбир с 600 фнт.: перегруз, в скобках «Сила × 15 × 2»")

# ---------------------------------------------------------------- множитель кампании — тот же в обоих местах
form = gm.get(f"/screen/nums?c={cid}").get_data(as_text=True)
was = H.unescape(re.search(r'name="rn_was" value="([^"]*)"', form)[1])
from turntables import rule_nums as RN
gm.post("/screen/nums", data={"csrf_token": gm.t, "c": cid, "rn_form": "1", "rn_was": was, "all": "",
                              **{"rn_" + k: str(v) for k, v in {**json.loads(was), "carry": "10"}.items() if not (RN.NUMS[k]["kind"] == "bool" and str(v) == "0")}})
with A.app.test_request_context():
    from flask import session
    session["user_id"] = seed.uid["gm"]
    ch = A.get_character(hero["bugbear"])
    nums = A.campaign_rules(cid)["nums"]
    body = {n: v for n, v, e in EX.body_numbers(ch["calc"], nums=nums)}
    inv = A.inventory_view(ch, True)
ok(nums["carry"] == 10 and inv["carry"] == st * 20 and body["Грузоподъёмность"] == f"{st * 20} фнт." and inv["carry_how"] == "Сила × 10 × 2",
   f"Мастер поставил Сила × 10: багбир несёт {inv['carry']} и там, и там ({inv['carry_how']})")
page = words(pl.get(f"/character/{hero['bugbear']}").get_data(as_text=True))
ok("(Сила × 10 × 2)" in page and "Сила × 15" not in page.split("Перегруз: герой несёт")[1][:300], "и в плашке перегруза — число кампании, не «15»")
print("ALL OK")
