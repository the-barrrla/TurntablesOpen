"""Запреты заклинаний в кампании: выключенные книги и отдельные заклинания не предлагаются ни в одном месте выбора
(конструктор, повышение уровня, замена известного и заклинания подкласса, подготовка, выборы умений), уже записанное
остаётся с пометкой в чеке, выданное умением — в листе с пометкой; по умолчанию разрешено всё."""
import json
import re
from common import *  # noqa: F401,F403
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями)
from turntables import dnd_data as D
from turntables import spell_rules as R

gm = seed.gm
cid = seed.cid
hero = q("SELECT c.id FROM characters c JOIN users u ON u.id = c.owner_id WHERE u.username = 'pl' LIMIT 1")[0]["id"]
sid = lambda en: D.spell_by_en(en)["id"]      # noqa: E731
BASE = {"str": 10, "dex": 14, "con": 14, "int": 14, "wis": 14, "cha": 16}
books_with_spells = [b for b, (n, _) in R.book_counts().items() if n]
camp = lambda: q("SELECT * FROM campaigns WHERE id = ?", (cid,))[0]      # noqa: E731


def put(**data):
    data = dict({"race": "human", "background": "sage", "abilities_base": BASE}, **data)
    x("UPDATE characters SET data = ?, updated_at = ? WHERE id = ?", (json.dumps(data), A.now() + str(len(json.dumps(data))), hero))
    A._PROBLEM_CACHE.clear()


def view():
    """Чек готовности, план повышения, пометки листа и пул подготовки героя — в одном запросе."""
    with A.app.test_request_context():
        A.session["uid"] = 1
        ch = A.get_character(hero)
        pool = {sp["id"] for sp in D.prepare_pool(ch["data"], ch["calc"], True, A.campaign_spells_banned(ch))}
        return [p["text"] for p in A.character_problems(ch)], A.levelup_plan(ch), A.spell_ban_notes(ch), pool


def save(books_on=None, spells_on=None, marker=True):
    form = {"csrf_token": gm.t, "name": "Тест", "status": "current", "number": "1", "method": ["standard"], "feat_on": ["4"],
            "tce_optional": "1"}
    if marker:
        form.update(spell_rules="1", book_on=books_with_spells if books_on is None else books_on,
                    spell_on=list(D.SPELLS_BY_ID) if spells_on is None else spells_on)
    r = gm.post(f"/campaign/{cid}/edit", data=form)
    A._PROBLEM_CACHE.clear()
    return r


# ---------------------------------------------------------------- данные и настройки
ok(len(D.SPELLS) == 760 and sum(n for n, _ in R.book_counts().values()) == 760 and R.book_counts()["scag"] == (0, 0),
   "справочник: 760 заклинаний в 18 книгах с заклинаниями, SCAG — без своих записей")
ok(R.banned_ids({"xge"}, set()) == {s["id"] for s in D.SPELLS if s["book_id"] == "xge"} and R.banned_ids(set(), {"shield", "нет-такого"}) == {"shield"},
   "запрещённые: все заклинания выключенной книги и выключенные по одному (неизвестные ID отбрасываются)")
forced = R.forced_grants()
ok("тифлинг" in forced["hellish-rebuke"] and any("Клятвопреступник" in s for s in forced["hellish-rebuke"])
   and any("Цепи Карцери" in s for s in forced["hold-monster"]) and "faerie-fire" in forced and sid("Catapult") not in forced,
   "выдаваемые автоматически: раса, подкласс, воззвание; расширенный список не считается выдачей")
c = camp()
ok(c["spell_books_off"] == "" and c["spells_off"] == "" and not A.rules_of(c)["spells_banned"], "по умолчанию всё разрешено")
html = gm.get(f"/campaign/{cid}/edit").get_data(as_text=True)
ok('name="spell_rules"' in html and html.count('name="book_on"') == len(books_with_spells) and html.count('name="spell_on"') == 760
   and "выдаётся автоматически: тифлинг" in html and "всё равно будут выданы умениями" in html,
   "в настройках кампании — книги, все 760 заклинаний и пометки о выдаваемых умениями")

ok(save(books_on=[b for b in books_with_spells if b != "xge"],
        spells_on=[i for i in D.SPELLS_BY_ID if i not in ("shield", "scorching-ray", "true-seeing", "hellish-rebuke", "thaumaturgy",
                                                          "command", "charm-person")]).status_code == 302, "запреты сохранены")
c = camp()
ok(c["spell_books_off"] == "xge" and set(c["spells_off"].split(",")) == {"shield", "scorching-ray", "true-seeing", "hellish-rebuke",
                                                                          "thaumaturgy", "command", "charm-person"},
   f"в базе выключенные книги и заклинания ({c['spell_books_off']}; {c['spells_off']})")
banned = A.rules_of(c)["spells_banned"]
ok(sid("Catapult") in banned and "shield" in banned and sid("Fireball") not in banned, "запрещённые: книга XGE и отдельные заклинания")
save(marker=False)
ok(camp()["spells_off"] == c["spells_off"] and camp()["spell_books_off"] == "xge", "форма без раздела «Заклинания» запретов не меняет")
html = gm.get(f"/campaign/{cid}/edit").get_data(as_text=True)
checked = lambda name, value: bool(re.search(rf'name="{name}" value="{value}"\s+checked', html))      # noqa: E731
ok(not checked("book_on", "xge") and checked("book_on", "phb") and not checked("spell_on", "shield") and checked("spell_on", "fireball"),
   "страница показывает сохранённые запреты")
ok(f"Заклинаний под запретом: {len(banned)}" in gm.get("/").get_data(as_text=True), "панель Мастера: сколько заклинаний под запретом")

# ---------------------------------------------------------------- конструктор
page = gm.get(f"/character/{hero}/edit").get_data(as_text=True)
ok('"spells_banned"' in page and '"shield"' in page and "banned().has" in page, "конструктор получает запреты кампании и фильтрует по ним")

# ---------------------------------------------------------------- чек: уже записанное остаётся с пометкой
put(**{"class": "sorcerer", "subclass": "wild", "level": 3,
       "spell_ids": [sid("Fire Bolt"), sid("Light"), sid("Mage Hand"), sid("Ray of Frost"), sid("Shield"), sid("Catapult"), sid("Magic Missile"), sid("Sleep")]})
probs, plan, notes, _ = view()
ok(any("Не по правилам кампании" in p and "Щит" in p and D.SPELLS_BY_ID[sid("Catapult")]["name"] in p for p in probs)
   and "shield" in json.loads(q("SELECT data FROM characters WHERE id = ?", (hero,))[0]["data"])["spell_ids"],
   "выбранные раньше запрещённые заклинания не удаляются, а отмечены в чеке")
ok(notes.get("shield") == "не по правилам кампании", "в листе у выбранного запрещённого — «не по правилам кампании»")

# ---------------------------------------------------------------- повышение: новые и замена известного
new_ids = {s["id"] for s in plan["spells"]}
ok("scorching-ray" not in new_ids and not any(D.SPELLS_BY_ID[i]["book_id"] == "xge" for i in new_ids) and sid("Misty Step") in new_ids,
   "повышение: запрещённые не предлагаются среди новых заклинаний")
to_ids = {s["id"] for s in plan["swap_to"]}
ok(plan["swap_from"] and "scorching-ray" not in to_ids and sid("Misty Step") in to_ids, "повышение: запрещённые не предлагаются для замены известного")
lid = x("INSERT INTO levelups (campaign_id, character_id, from_level, created_at) VALUES (?, ?, 3, ?)", (cid, hero, A.now()))
r = gm.post(f"/levelup/{lid}", data={"csrf_token": gm.t, "hp_mode": "avg", "spell": ["scorching-ray"]})
ok("scorching-ray" not in json.loads(q("SELECT data FROM characters WHERE id = ?", (hero,))[0]["data"]).get("spell_ids", []),
   "повышение: запрещённое заклинание, присланное в форме, не записывается")

# замена заклинания подкласса (Аберрантный разум): запрещённое не предлагается
put(**{"class": "sorcerer", "subclass": "aberrant_mind", "level": 3, "spell_ids": [sid("Fire Bolt"), sid("Light"), sid("Mage Hand"),
                                                                                    sid("Ray of Frost"), sid("Magic Missile"), sid("Sleep"), sid("Burning Hands"), sid("Chromatic Orb")]})
_, plan, _, _ = view()
sub_to = {s["id"] for s in plan["sub_swap_to"]}
ok(plan["sub_swap_from"] and "charm-person" not in sub_to and sid("Hold Person") in sub_to,
   "замена заклинания подкласса: запрещённые не предлагаются")

# ---------------------------------------------------------------- выборы умений (тип spell): арканум колдуна
put(**{"class": "warlock", "subclass": "fiend", "level": 10, "choices": {"pact": ["chain"]}})
_, plan, _, _ = view()
arc = next(p for p in plan["picks"] if p["set"] == "arcanum6")
ok("true-seeing" not in {o["id"] for o in arc["options"]} and sid("Mass Suggestion") in {o["id"] for o in arc["options"]},
   "выбор умения (Таинственный арканум): запрещённые не предлагаются")

# ---------------------------------------------------------------- выдано умением: остаётся в листе с пометкой
put(**{"race": "tiefling", "class": "fighter", "level": 5})
_, _, notes, _ = view()
ok(notes.get("hellish-rebuke") == "запрещено в кампании, выдано: Тифлинг" and notes.get("thaumaturgy", "").startswith("запрещено в кампании, выдано"),
   f"выданное расой запрещённое заклинание остаётся в листе с пометкой ({notes})")
probs, _, _, _ = view()
ok(not any("Не по правилам кампании" in p for p in probs), "выданное умением не считается нарушением в чеке")
sheet = gm.get(f"/character/{hero}").get_data(as_text=True)
ok("Адское возмездие" in sheet and "запрещено в кампании, выдано: Тифлинг" in sheet, "лист героя: заклинание на месте, пометка видна")

# ---------------------------------------------------------------- подготовка на день
put(**{"class": "cleric", "subclass": "life", "level": 3})
_, _, _, pool = view()
ok("command" not in pool and sid("Guiding Bolt") in pool, "подготовка: запрещённые не предлагаются")
page = gm.get(f"/character/{hero}/prepare").get_data(as_text=True)
ok('value="command"' not in page and f'value="{sid("Guiding Bolt")}"' in page, "страница подготовки: запрещённых нет в списке")

# ---------------------------------------------------------------- снова всё разрешено
save()
put(**{"class": "sorcerer", "subclass": "wild", "level": 3, "spell_ids": [sid("Fire Bolt"), sid("Shield")]})
probs, plan, notes, pool = view()
ok(camp()["spell_books_off"] == "" and camp()["spells_off"] == "" and not notes and not any("Не по правилам кампании" in p for p in probs)
   and "scorching-ray" in {s["id"] for s in plan["spells"]}, "все книги и заклинания снова включены — запретов нет")
print("ALL OK")
