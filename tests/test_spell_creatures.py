"""Существа из описаний заклинаний, которых нет в SRD (turntables/monsters_extra.py): фамильяры, скакуны и демоны из книг
и приключений и духи заклинаний призыва. Они в бестиарии, на них ведут ссылки из описаний заклинаний, игрок видит
своих (облик фамильяра или скакуна, дух своего заклинания), духи не попадают в дикие формы и фильтр по опасности."""
import json
import re

from common import *  # noqa: F401,F403
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями)
from turntables import bestiary as B
from turntables import combat_rules as CR
from turntables import companions as K
from turntables import dnd_data as D
from turntables import monster_spells as MS
from turntables import shapes
from turntables.monsters_extra import EXTRA

gm = seed.gm
by = {m["id"]: m for m in EXTRA}

# 1. все упоминания «… [english]» в описаниях заклинаний — заклинания или существа бестиария (кроме предмета)
miss = set()
for sp in D.SPELLS:
    for fld in ("desc", "higher"):
        for m in re.finditer(r"\[([^\]\n]+)\]", sp.get(fld) or ""):
            en = m.group(1).strip().replace("’", "'").lower()
            if not D.spell_by_en(en) and en not in B.SRD_BY_EN:
                miss.add(en)
ok(miss == {"spelljamming helm"}, f"без ссылки остался только магический руль (предмет): {miss}")
ok(len(EXTRA) == 22 and all(B.SRD_BY_ID[m["id"]] is m for m in EXTRA), "22 существа добавлены к бестиарию")
refs = {obj["id"]: part for part, kind, obj in D.desc_refs(D.SPELLS_BY_ID["find-familiar"]["desc"]) if kind == "monster"}
ok(refs.get("abyssal-chicken") == "курица Бездны [abyssal chicken]" and refs.get("tressym") == "трессим [tressym]",
   "«Поиск фамильяра»: курица Бездны и трессим — ссылки целиком")

# 2. духи: заклинание существует, числа — для его круга, нет опасности и опыта
spirits = [m for m in EXTRA if m.get("summon")]
ok(len(spirits) == 11, "11 духов заклинаний призыва")
for m in spirits:
    sp = D.SPELLS_BY_ID[m["summon"]]
    ok(m["cr"] == "—" and m["xp"] == 0 and m["pb"] is None and f"ячейки {sp['level']} круга" in m["notes"]
       and f"«{sp['name']}»" in m["notes"], f"{m['name']}: дух «{sp['name']}», числа для {sp['level']} круга")
ok(by["aberrant-spirit"]["ac"] == 15 and by["construct-spirit"]["ac"] == 17 and by["draconic-spirit"]["ac"] == 19,
   "КД духа — основа + круг: аберрация 11 + 4, конструкт 13 + 4, дракон 14 + 5")
sb = B.statblock(by["fey-spirit"])
ok([b["n"] for b in sb["bonus"]] == ["Шаг феи"] and sb["cr"] == "—", "статблок духа феи: бонусное действие «Шаг феи»")

# 3. дикие формы — только настоящие звери; фильтр по опасности духов не показывает
ids = {b["ref"] for b in shapes.beasts(1)}
ok({"srd:fox", "srd:hare", "srd:almiraj"} <= ids and "srd:bestial-spirit" not in ids, "лиса и заяц — облики друида, дух зверя — нет")
with A.app.app_context():
    db = A.get_db()
    ok("bestial-spirit" in {m["id"] for m in B.search(db)[1]}, "без фильтра духи в списке")
    ok(not any(m.get("summon") for m in B.search(db, cr_max="1")[1]) and "fox" in {m["id"] for m in B.search(db, cr_max="1")[1]},
       "фильтр «опасность до 1»: лиса есть, духов нет")

# 4. колдовство барлгуры и атака теневого демона разбираются для боя
ms = MS.parse(by["barlgura"])
ok(ms and ms["dc"] == 13 and ms["ability"] == "wis" and {s["id"] for s in ms["spells"]} ==
   {"phantasmal-force", "entangle", "disguise-self", "invisibility"} and not ms["unknown"],
   f"барлгура: Сл 13, 4 заклинания «в день»: {ms and [s['id'] for s in ms['spells']]}")
claws = CR.parse_monster_attack(by["shadow-demon"]["actions"][0]["l"])
ok(claws["bonus"] == 5 and claws["dmg"] == "2к6+3" and claws["dtype"] == "психический" and not claws["extra"],
   f"когти теневого демона: +5, 2к6+3 психической энергией, без лишнего урона: {claws}")

# 5. страницы: Мастеру — статблок и ссылка из заклинания; список с духами без опасности
h = gm.get("/bestiary/m/srd:tressym").get_data(as_text=True)
ok("Трессим" in h and "Видит невидимое" in h and "Storm King" in h, "страница трессима у Мастера")
h = gm.get("/bestiary/m/srd:fey-spirit").get_data(as_text=True)
ok("Дух феи" in h and "Бонусные действия" in h and "Шаг феи" in h, "страница духа феи: бонусное действие")
h = gm.get("/bestiary").get_data(as_text=True)
ok("Курица Бездны" in h and h.count(" data-nocr data-hp=") == sum(m["cr"] == "—" for m in A.bestiary.SRD) and sum(bool(m.get("summon")) for m in A.bestiary.SRD) == 11,
   "в списке бестиария новые существа; у духов призыва и у орудий нет опасности")
h = gm.get("/ref/spells/find-familiar").get_data(as_text=True)
ok('href="/bestiary/m/srd:tressym"' in h and 'href="/bestiary/m/srd:abyssal-chicken"' in h, "«Поиск фамильяра» у Мастера ведёт на трессима")
h = gm.get("/ref/spells/summon-draconic-spirit").get_data(as_text=True)
ok('href="/bestiary/m/srd:draconic-spirit"' in h, "«Призыв духа дракона» ведёт на духа дракона")

# 6. лист: облики с разрешения Мастера; игрок видит своих существ, а не чужих
calc = D.compute({"class": "wizard", "level": 7, "spell_ids": ["find-familiar", "find-greater-steed"]})
items = {i["key"]: i for i in K.for_hero(calc, {})}
fam = {f["ref"]: f["name"] for f in items["familiar"]["forms"]}
ok(fam.get("tressym") == "Трессим (с разрешения Мастера)" and fam.get("owl") == "Сова", "фамильяр: трессим — с разрешения Мастера")
steed = {f["ref"]: f["name"] for f in items["find-greater-steed"]["forms"]}
ok(steed.get("peryton") == "Перитон" and steed.get("dragonnel") == "Драконнель (с разрешения Мастера)", "высший скакун: перитон и драконнель")
calc = D.compute({"class": "wizard", "level": 9, "abilities_base": {"int": 18}, "spell_ids": ["summon-draconic-spirit", "spirit-of-death"]})
items = {i["key"]: i for i in K.for_hero(calc, {})}
dc = calc["spell"]["dc"]
drag, reap = items["summon-draconic-spirit"]["sb"], items["spirit-of-death"]["sb"]
ok(drag["name"] == "Дух дракона" and f"Сл {dc}" in str(drag["actions"][-1]["l"]) and "Оружие дыхания" in str(drag["actions"][0]["l"]),
   "лист: дух дракона со Сл героя и дыханием в мультиатаке")
ok(reap["name"] == "Дух жнеца" and f"Сл {dc}" in str(reap["bonus"][0]["l"]), "лист: дух жнеца со Сл героя")

hero = q("SELECT c.id FROM characters c JOIN users u ON u.id = c.owner_id WHERE u.username = 'pl' LIMIT 1")[0]["id"]
x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps({"race": "human", "class": "warlock", "level": 9, "choices": {"pact": ["chain"]},
                                                              "abilities_base": {"cha": 18}, "spell_ids": ["summon-fey"]}), hero))
pl, pl2 = client("pl", create=False), client("pl2")
r = pl.get("/bestiary/m/srd:tressym")
ok(r.status_code == 200 and "Существо вашего героя" in r.get_data(as_text=True), "игрок с Договором цепи видит трессима")
r = pl.get("/bestiary/m/srd:fey-spirit")
ok(r.status_code == 200 and "Призыв духа феи" in r.get_data(as_text=True), "игрок с «Призывом духа феи» видит духа феи")
ok(pl.get("/bestiary/m/srd:reaper-spirit").status_code == 403, "дух чужого заклинания закрыт")
ok(pl2.get("/bestiary/m/srd:fey-spirit").status_code == 403, "другой игрок духа феи не видит")
print("ALL OK")
