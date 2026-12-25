"""«Удвоенное заклинание» — только тому, что нацелено на одно существо и не «на себя» (Книга игрока, с. 102).

Раньше сайт угадывал это по словам описания: «Лечению ран» и «Лечащему слову» вариант не показывал (слово «Существо» там с заглавной),
зато предлагал его «Замедлению», «Пляшущей молнии», «Опутыванию», стенам и призывам (RC-15). Теперь ответ берётся из сверенной таблицы целей."""
import json

from common import *
import seed  # noqa: F401

from turntables import dnd_data as D
from turntables import metamagic as MM
from turntables import spell_numbers as SN
from turntables import spell_numbers_data as SD

AB = {"str": 8, "dex": 14, "con": 14, "int": 10, "wis": 12, "cha": 16}
twin = lambda s: "twinned" in MM.fits(D.SPELLS_BY_ID[s])      # noqa: E731
names = lambda ids: ", ".join(D.SPELLS_BY_ID[i]["name"] for i in ids)      # noqa: E731

# ---------------------------------------------------------------- находка: кому вариант не показывался и кому показывался зря
lost = ["cure-wounds", "healing-word", "phantasmal-force", "beast-sense"]
ok(all(twin(s) for s in lost), f"одна цель-существо — можно удвоить: не вышло у {names([s for s in lost if not twin(s)])}")
many = ["slow", "chain-lightning", "prayer-of-healing", "mass-heal", "beacon-of-hope", "compulsion", "telepathic-bond", "scatter", "divine-word", "plane-shift"]
ok(not any(twin(s) for s in many), f"целей несколько — удвоить нельзя: вышло у {names([s for s in many if twin(s)])}")
area = ["entangle", "grease", "hypnotic-pattern", "black-tentacles", "wall-of-fire", "fire-storm", "tsunami", "thunderclap", "earth-tremor", "fireball", "web"]
ok(not any(twin(s) for s in area), f"область — удвоить нельзя: вышло у {names([s for s in area if twin(s)])}")
made = ["mage-hand", "spiritual-weapon", "flaming-sphere", "conjure-animals", "summon-beast", "find-familiar", "arcane-hand", "guardian-of-faith", "maximilians-earthen-grasp"]
ok(not any(twin(s) for s in made), f"создание или призыв — цели-существа нет: вышло у {names([s for s in made if twin(s)])}")
things = ["heat-metal", "catapult", "light", "magic-stone", "knock", "arcane-lock", "gentle-repose", "goodberry", "magic-weapon"]
ok(not any(twin(s) for s in things), f"цель — вещь или труп: вышло у {names([s for s in things if twin(s)])}")
two = ["acid-splash", "magic-missile", "scorching-ray", "eldritch-blast", "chaos-bolt", "ice-knife", "bless", "bane"]
ok(not any(twin(s) for s in two), f"«одно или два», лучи, стрелы, перескок и взрыв — удвоить нельзя: вышло у {names([s for s in two if twin(s)])}")
keep = ["haste", "hold-person", "fire-bolt", "polymorph", "banishment", "invisibility", "greater-invisibility", "disintegrate", "levitate", "heal", "power-word-kill", "hex",
        "guidance", "vicious-mockery", "charm-person", "dominate-monster", "true-strike", "telepathy", "resilient-sphere", "telekinesis"]
ok(all(twin(s) for s in keep), f"одна цель — можно, как и было: не вышло у {names([s for s in keep if not twin(s)])}")
ok(not any(twin(s["id"]) for s in D.SPELLS if (s.get("range") or "").lower().startswith("на себя")), "заклинание «на себя» удвоить нельзя")
ok(twin("dragon-roar") and twin("shadow-bite") and twin("strength-of-an-ox") and not twin("grim-siphon") and not twin("gaeas-hand") and not twin("explosive-seed"),
   "homebrew: одна цель — можно, двое, создание и взрыв — нет")

# ---------------------------------------------------------------- поправки к таблице целей не расходятся с ней самой
aim = lambda i: SN.aim_kind(i, SN.AUTO[i])      # noqa: E731
ok(not (SD.TWIN_NO | SD.TWIN_YES) - set(D.SPELLS_BY_ID), f"все поправки — про заклинания из справочника: {(SD.TWIN_NO | SD.TWIN_YES) - set(D.SPELLS_BY_ID)}")
ok(not SD.TWIN_NO & SD.TWIN_YES, "заклинание не стоит в двух списках сразу")
ok(all(aim(i) == "one" for i in SD.TWIN_NO), f"в «нельзя» только те, кому окно отмечает одну цель: {[i for i in SD.TWIN_NO if aim(i) != 'one']}")
ok(not any(aim(i) == "one" for i in SD.TWIN_YES), f"в «можно» только те, кому окно одной цели не отмечает: {[i for i in SD.TWIN_YES if aim(i) == 'one']}")
book = [s["id"] for s in D.SPELLS if not s["book_id"].startswith("hb-") and twin(s["id"])]
ok(len(book) == 141, f"книжных заклинаний на одну цель — 141, сверены по тексту: {len(book)}")

# ---------------------------------------------------------------- своё заклинание: по основе, а с нуля — по тексту
own = lambda desc, base="", reach="60 фт.": "twinned" in MM.fits({"id": "own-9", "own": True, "base": base, "range": reach, "desc": desc, "time": "1 действие",      # noqa: E731
                                                                   "duration": "Мгновенная"})
ok(own("Существо, которого вы касаетесь, восстанавливает 2к8 хитов.", reach="Касание"), "своё с нуля: «Существо» с заглавной — тоже одна цель")
ok(not own("Вы изменяете время для не более шести существ по вашему выбору."), "своё с нуля: «не более шести существ» — целей много")
ok(not own("Каждое из шести существ на ваш выбор восстанавливает 2к8 хитов."), "своё с нуля: «каждое из шести существ» — целей много")
ok(not own("Молния бьёт цель. Затем три разряда перепрыгивают с неё на другие цели."), "своё с нуля: разряды перепрыгивают — целей много")
ok(not own("Все существа в кубе с длиной ребра 40 футов делают спасбросок."), "своё с нуля: куб — область")
ok(own("что угодно", base="cure-wounds", reach="Касание") and not own("Существо получает урон.", base="slow"), "своё на основе книжного — как основа")
ok(not own("Существо получает урон.", base="cure-wounds", reach="На себя"), "своё «на себя» удвоить нельзя и с основой на одну цель")

# ---------------------------------------------------------------- за столом: чародей удваивает «Лечение ран», а «Замедлению» вариант не достаётся
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "2", "hp_mode": "std"}])})
g1, g2 = [f"en:{r['id']}" for r in q("SELECT id FROM combatants WHERE kind='enemy' ORDER BY id")]
E_, T_ = f"pc:{elara}", f"pc:{torin}"
st = lambda ch: json.loads(q("SELECT data FROM character_state WHERE character_id=?", (ch,))[0]["data"])      # noqa: E731
left = lambda: next((r["cur"] for r in st(elara).get("resources") or [] if r["key"] == "sorcery"), None)      # noqa: E731
last = lambda n=4: " | ".join(r["text"] for r in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT ?", (n,)))      # noqa: E731
SPELLS = ["cure-wounds", "healing-word", "slow", "haste"]
d = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
d.update({"race": "human", "subrace": "standard", "class": "sorcerer", "subclass": "wild", "level": 9, "abilities_base": AB, "feats": [], "spell_ids": SPELLS, "prepared_ids": SPELLS,
          "react_off": []})
d["choices"] = dict(d.get("choices") or {}, metamagic=["twinned", "subtle"])
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
x("INSERT OR IGNORE INTO character_state (character_id, data, updated_at) VALUES (?, '{}', '')", (elara,))
x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps({"resources": [{"key": "sorcery", "name": "Единицы чародейства", "cur": 9, "max": 9, "reset": "long"}]}), elara))
A._PROBLEM_CACHE.clear()
gm.post(f"/character/{torin}/track", data={"csrf_token": gm.t, "op": "damage", "n": "23"})
ok(st(torin)["hp"] == 5, f"Торин ранен: {st(torin)['hp']}")
page = pl2.get(f"/campaign/{cid}/action?actor={E_}").get_data(as_text=True)
mm = {s["id"]: s["mm"] for s in json.loads(page.split("AWD.SP = ", 1)[1].split(";\n", 1)[0])}          # варианты окно получает списком при каждом заклинании
ok("twinned" in mm["cure-wounds"] and "twinned" in mm["healing-word"] and "twinned" in mm["haste"], f"окно предлагает «Удвоенное» лечению: {mm}")
ok("twinned" not in mm["slow"] and "subtle" in mm["slow"], f"а «Замедлению» — только «Неуловимое»: {mm['slow']}")


def cast(spell, *who, mm=(), **kw):
    sp = D.SPELLS_BY_ID[spell]
    x("UPDATE combatants SET econ='{}'")
    return pl2.post(f"/campaign/{cid}/action", data=dict({"csrf_token": pl2.t, "actor": E_, "type": "spell", "src_sel": f"src-spell={spell}", "desc": sp["name"], "econ": "action",
                                                          "cast_way": "", "slot": str(sp["level"] or ""), "effect": "none", "target": list(who), "mm": list(mm)}, **kw))


was = left()
cast("cure-wounds", T_, E_, mm=["twinned"], effect="heal", amount="6")
ok(left() == was - 1 and "Удвоенное заклинание" in last() and st(torin)["hp"] == 11, f"«Лечение ран» удвоено за 1 единицу, Торин вылечен: {left()} из {was}, {last()}")
cast("healing-word", T_, E_, mm=["twinned"], effect="heal", amount="3", econ="bonus")
ok(left() == was - 2 and st(torin)["hp"] == 14, f"«Лечащее слово» — тоже: {left()}, {last(2)}")
cast("slow", g1, g2, mm=["twinned"])
ok(left() == was - 2 and "Удвоенное" not in last(2), f"«Замедлению» вариант не достаётся и единиц не тратит: {left()}, {last(2)}")
print("ALL OK")
