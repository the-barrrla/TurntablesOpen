"""Допуск книг для рас, подклассов и предысторий (turntables/book_rules.py): выключенного нет в конструкторе, повышении, случайном
герое и записках; прямым запросом запрет не обойти; у выбравших раньше ничего не пропадает; своя раса случайно не
выключается; по умолчанию разрешено всё."""
import json
import re
from common import *  # noqa: F401,F403
import seed  # noqa: F401
from turntables import book_rules as B
from turntables import dnd_data as D
seed.free_sheets()        # здесь проверяют другое: игрок правит своего героя сам

gm, cid = seed.gm, seed.cid
pl = client("pl", create=False)
hero = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
RACES = [r["id"] for r in D.RACES]
SUBS = [B.sub_key(c["id"], s["id"]) for c in D.CLASSES for s in c["subclasses"] if not B.is_hb(s)]        # архетипы homebrew — test_homebrew_rules.py
BOOKS = [b["id"] for k in ("rb_books", "rb_fan") for b in B.page()[k]]
BASE = {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8}
stored = lambda: q("SELECT books_off FROM campaigns WHERE id = ?", (cid,))[0]["books_off"]      # noqa: E731
text = lambda r: r.get_data(as_text=True)      # noqa: E731


def put(**data):
    data = dict({"race": "human", "subrace": "standard", "background": "sage", "abilities_base": BASE}, **data)
    x("UPDATE characters SET data = ?, updated_at = ? WHERE id = ?", (json.dumps(data), A.now() + str(len(json.dumps(data))), hero))
    A._PROBLEM_CACHE.clear()


def data_of(i):
    return json.loads(q("SELECT data FROM characters WHERE id = ?", (i,))[0]["data"])


def view():
    with A.app.test_request_context():
        A.session["uid"] = 1
        ch = A.get_character(hero)
        return A.character_problems(ch), A.levelup_plan(ch)


BGS = [b["id"] for b in D.BACKGROUNDS]
FEATS = [f["id"] for f in D.FEATS]


CLASSES = [c["id"] for c in D.CLASSES]


def save(books=(), races=(), subs=(), bgs=(), feats=(), marker=True, shown_races=None, camp=None, classes=()):
    """books, races, subs, bgs — что выключить."""
    form = {"csrf_token": gm.t, "name": "Тест", "status": "current", "number": "1", "method": ["standard", "manual"], "feat_on": ["1", "4"], "tce_optional": "1"}
    if marker:
        shown = shown_races or list(D.RACES_BY_ID)        # по умолчанию на странице видны все, и своя раса тоже
        form.update(book_rules="1", rb_book_shown=" ".join(BOOKS), rb_race_shown=" ".join(shown), rb_sub_shown=" ".join(SUBS), rb_bg_shown=" ".join(BGS),
                    rb_book=[b for b in BOOKS if b not in books], rb_race=[r for r in shown if r not in races],
                    rb_sub=[s for s in SUBS if s not in subs], rb_bg=[b for b in BGS if b not in bgs],
                    rb_feat_shown=" ".join(FEATS), rb_feat=[f for f in FEATS if f not in feats],
                    rb_class_shown=" ".join(CLASSES), rb_class=[c for c in CLASSES if c not in classes])
    r = gm.post(f"/campaign/{camp or cid}/edit", data=form)
    assert r.status_code == 302, r.status_code
    A._PROBLEM_CACHE.clear()


def post(url, data, who=pl, camp=None, **form):
    return who.post(url, data={"csrf_token": who.t, "name": "Проба", "campaign_id": camp or cid, "data": json.dumps(data), **form})


# ---------------------------------------------------------------- книги и настройки
p = B.page()
ok(sum(b["races"] for k in ("rb_books", "rb_fan") for b in p[k]) == len(D.RACES) + sum(len(r.get("also") or []) + len(B._guest_subs(r)) for r in D.RACES) and sum(b["subs"] for k in ("rb_books", "rb_fan") for b in p[k]) == len(SUBS),
   f"каждая раса и каждый подкласс отнесены к книге ({len(BOOKS)} книг, {len(SUBS)} подклассов)")
ok(p["rb_books"][0]["id"] == "phb" and p["rb_books"][0]["races"] == 9 and p["rb_books"][0]["subs"] == 40 and len(p["rb_fan"]) == 8,
   "Книга игрока — первая: 9 рас и 40 подклассов; сторонние материалы отдельно")
c = q("SELECT * FROM campaigns WHERE id = ?", (cid,))[0]
ok(stored() == "" and not A.rules_of(c)["races_banned"] and not A.rules_of(c)["subs_closed"] and "под запретом" not in text(gm.get("/")), "по умолчанию разрешено всё")
save()
ok(stored() == "", "сохранили настройки, ничего не меняя, — запретов не появилось")
save(books=["tce"], races=["kenku"], subs=["wizard/evocation"])
html = text(gm.get(f"/campaign/{cid}/edit"))
on = lambda name, v: bool(re.search(rf'name="{name}" value="{v}"\s+checked', html))      # noqa: E731
ok(not on("rb_book", "tce") and on("rb_book", "phb") and not on("rb_race", "kenku") and on("rb_race", "elf")
   and not on("rb_sub", "wizard/evocation") and on("rb_sub", "wizard/abjuration"), "страница показывает сохранённое")
was = stored()
save(marker=False)
ok(stored() == was, "форма без раздела книг ничего не меняет")
home = text(gm.get("/"))
ok("Рас под запретом: 2" in home and "Подклассов под запретом: 31" in home, "панель Мастера: сколько рас и подклассов под запретом")

# своя раса: появилась, пока страница настроек была открыта, — не выключается; книгой не выключается никогда
r = x("INSERT INTO ref_edits (kind, rid, own, data, rev, created_at, updated_at) SELECT 'race', 'my-1', 1, ?, COALESCE(MAX(rev), 0) + 1, ?, ? FROM ref_edits",
      (json.dumps({"name": "Каменный народ", "like": "kenku"}), A.now(), A.now()))
with A.app.test_request_context():
    from turntables import homebrew as HB
    HB.sync(A.get_db())
ok("my-1" in D.RACES_BY_ID, "своя раса на основе справочной создана")
save(books=BOOKS, races=RACES, shown_races=RACES)
with A.app.test_request_context():
    rules = A.campaign_rules(cid)
    ok("my-1" not in rules["races_banned"] and set(RACES) <= rules["races_banned"] and set(SUBS) == rules["subs_closed"],
       "выключены все книги и все показанные расы — своя раса осталась")
save(races=["my-1"], shown_races=RACES + ["my-1"])
with A.app.test_request_context():
    ok(A.campaign_rules(cid)["races_banned"] == {"my-1"}, "саму по себе свою расу выключить можно")

# ---------------------------------------------------------------- конструктор: предлагается только разрешённое, прямой запрос отклоняется
save(books=["tce"], races=["kenku"], subs=["wizard/evocation"])
page = text(pl.get("/character/new"))
ok('"races_banned": ["custom-lineage", "kenku"]' in page and '"wizard/evocation"' in page and "raceOff(r.id)" in page and "openSubs" in page, "конструктор получает запреты кампании")
n = len(q("SELECT id FROM characters"))
new = {"race": "kenku", "class": "fighter", "background": "sage", "abilities_base": BASE, "ability_method": "standard"}
r = post("/character/new", new)
ok(len(q("SELECT id FROM characters")) == n and "Мастер выключил эту расу в кампании: Кенку" in text(r), "игрок: герой выключенной расы прямым запросом не создаётся")
x("UPDATE campaigns SET start_level = 3 WHERE id = ?", (cid,))
r = post("/character/new", dict(new, race="human", subrace="standard", **{"class": "wizard"}, subclass="evocation"))
ok(len(q("SELECT id FROM characters")) == n and "Мастер выключил этот подкласс" in text(r), "игрок: выключенный подкласс прямым запросом не проходит")
r = post("/character/new", dict(new, race="human", subrace="standard", **{"class": "wizard"}, subclass="abjuration"))
ok(len(q("SELECT id FROM characters")) == n + 1 and r.status_code == 302, "разрешённые раса и подкласс — герой создан")
mine = q("SELECT MAX(id) m FROM characters")[0]["m"]
r = post(f"/character/{mine}/edit", dict(data_of(mine), race="kenku", subrace=""))
ok(data_of(mine)["race"] == "human" and "Мастер выключил эту расу" in text(r), "черновик: сменить расу на выключенную нельзя")
put(**{"class": "wizard", "subclass": "abjuration", "level": 3})
r = post(f"/character/{hero}/edit", dict(data_of(hero), subclass="evocation"), rules_ack="1")
ok(data_of(hero)["subclass"] == "abjuration", "согласованный герой: выключенный подкласс не проходит даже с «Отправить Мастеру»")
r = post("/character/new", new, who=gm, owner_id=seed.uid["pl"])
gmh = q("SELECT MAX(id) m FROM characters")[0]["m"]
ok(r.status_code == 302 and data_of(gmh)["race"] == "kenku", "Мастеру запрет не мешает")

# ---------------------------------------------------------------- кто выбрал раньше: ничего не пропало, есть пометка
put(race="kenku", subrace="", **{"class": "wizard", "subclass": "evocation", "level": 3})
probs, _ = view()
got = [t["text"] for t in probs if t["text"].startswith("Не по правилам кампании")]
ok(got == [B.RACE_PROBLEM + ": Кенку", B.SUB_PROBLEM + ": " + next(s["name"] for s in D.CLASSES_BY_ID["wizard"]["subclasses"] if s["id"] == "evocation")]
   and all(t["level"] == "warn" for t in probs if t["text"] in got), "чек: раса и подкласс помечены «не по правилам кампании»")
from turntables import rulings as RL
ok(all(RL.is_rule(t) for t in got), "это нарушение, а не недобранный выбор: его решает Мастер")
r = post(f"/character/{hero}/edit", dict(data_of(hero), backstory="Новая строка"))
ok(data_of(hero)["race"] == "kenku" and data_of(hero).get("subclass") == "evocation" and data_of(hero).get("backstory") == "Новая строка",
   "лист с выбранным раньше сохраняется как обычно")
ok("Кенку" in text(pl.get(f"/character/{hero}")), "лист открывается, раса на месте")

# перенос в другую кампанию: там своя проверка
c2 = x("INSERT INTO campaigns (number, name, status, summary, created_at) VALUES (2, 'Вторая', 'current', '', ?)", (A.now(),))
x("INSERT INTO campaign_members VALUES (?, ?)", (c2, seed.uid["pl"]))
save(races=["tabaxi"], camp=c2)
x("UPDATE characters SET data = json_set(data, '$.race', 'tabaxi') WHERE id = ?", (mine,))
r = post(f"/character/{mine}/edit", data_of(mine), camp=c2)
ok(q("SELECT campaign_id FROM characters WHERE id = ?", (mine,))[0]["campaign_id"] == cid and "Мастер выключил эту расу" in text(r),
   "перенести героя в кампанию, где его раса выключена, игрок не может")

x("DELETE FROM campaigns WHERE id = ?", (c2,))

# ---------------------------------------------------------------- повышение уровня
put(**{"class": "wizard", "level": 1})
_, plan = view()
ids = {o["id"] for o in plan["sub_options"]}
ok(plan["needs_sub"] and "evocation" not in ids and "abjuration" in ids and "bladesinging" not in ids, f"повышение: выключенных подклассов нет ({len(ids)} вариантов)")
lid = x("INSERT INTO levelups (campaign_id, character_id, from_level, created_at) VALUES (?, ?, 1, ?)", (cid, hero, A.now()))
r = pl.post(f"/levelup/{lid}", data={"csrf_token": pl.t, "hp_mode": "avg", "subclass": "evocation"})
ok(data_of(hero)["level"] == 1 and not data_of(hero).get("subclass"), "повышение: выключенный подкласс, присланный прямым запросом, не проходит")
x("DELETE FROM levelups")
put(**{"class": "artificer", "level": 2, "infusions": []})
_, plan = view()
ok(plan["no_subs"] and not plan["needs_sub"], "у изобретателя без «Котла Таши» подклассов нет — повышение их не требует")
lid = x("INSERT INTO levelups (campaign_id, character_id, from_level, created_at) VALUES (?, ?, 2, ?)", (cid, hero, A.now()))
ok("Мастер выключил в кампании все варианты этого класса" in text(pl.get(f"/levelup/{lid}")), "страница повышения объясняет, почему подкласса не выбрать")
x("DELETE FROM levelups")
put(**{"class": "artificer", "level": 3})
probs, _ = view()
ok(any("в кампании они все выключены" in t["text"] and t["level"] == "warn" for t in probs), "чек изобретателя: подкласс решает Мастер, ошибкой это не считается")

# ---------------------------------------------------------------- записки нулевой сессии
x("DELETE FROM characters WHERE campaign_id = ? AND owner_id = ?", (cid, seed.uid["pl"]))
with A.app.test_request_context():
    A.zero_start(cid)
    A.get_db().execute("UPDATE zero_run SET phase = 'race' WHERE cid = ?", (cid,))
    A.get_db().execute("INSERT INTO zero_slip (cid, kind, uid, value, state) VALUES (?, 'class', ?, 'fighter', 'accepted')", (cid, seed.uid["pl"]))
    A.get_db().commit()
page = text(pl.get(f"/campaign/{cid}/zero"))
opts = json.loads(re.search(r"options: (\{.*\})\};</script>", page).group(1))
ok("kenku" not in {r["id"] for r in opts["race"]} and "elf" in {r["id"] for r in opts["race"]}, "записки: выключенной расы в списке нет")
r = pl.post(f"/campaign/{cid}/zero/slip", data={"csrf_token": pl.t, "action": "throw", "value": "kenku"})
ok(r.status_code == 400 and not q("SELECT 1 FROM zero_slip WHERE kind = 'race'"), "записки: выключенную расу прямым запросом не бросить")
# расу приняли запиской, а выключили потом: замок сильнее, героя создать можно
with A.app.test_request_context():
    A.get_db().execute("INSERT INTO zero_slip (cid, kind, uid, value, state) VALUES (?, 'race', ?, 'kenku', 'accepted')", (cid, seed.uid["pl"]))
    A.get_db().execute("UPDATE zero_run SET phase = 'room' WHERE cid = ?", (cid,))
    A.get_db().commit()
x("UPDATE campaigns SET start_level = 1 WHERE id = ?", (cid,))
r = post("/character/new", new)
ok(r.status_code == 302 and q("SELECT 1 FROM characters WHERE owner_id = ? AND campaign_id = ?", (seed.uid["pl"], cid)), "раса из принятой записки действует, даже если её выключили потом")

# ---------------------------------------------------------------- справочник
page = text(pl.get("/ref/races"))
ok(re.search(r'data-off>\s*<a href="/ref/races/kenku"', page) and "выключено в кампании" in page, "справочник: выключенная раса помечена")
ok("Мастер выключил эту расу в кампании" in text(pl.get("/ref/races/kenku")) and "Мастер выключил" not in text(pl.get("/ref/races/elf")), "запись расы: пометка о запрете")
ok("выключен в кампании" in text(pl.get("/ref/classes/wizard")), "запись класса: выключенные подклассы помечены")
with A.app.test_request_context():
    ok("Tasha" in B.notes(A.campaign_rules(cid)) and "Кенку" in B.notes(A.campaign_rules(cid)), "ширма правил: что выключено в кампании")

# ---------------------------------------------------------------- предыстории
ok(sum(b["bgs"] for k in ("rb_books", "rb_fan") for b in p[k]) == len(BGS) and next(b for b in p["rb_books"] if b["id"] == "phb")["bgs"] == 18
   and next(b for b in p["rb_books"] if b["id"] == "scag")["bgs"] == 12, f"каждая предыстория отнесена к книге ({len(BGS)})")
save(books=["ggr", "sato"], bgs=["sage"])
with A.app.test_request_context():
    banned = A.campaign_rules(cid)["bgs_banned"]
    ok(len(banned) == 13 and {"sage", "azorius_functionary", "planar_philosopher"} <= banned and "acolyte" not in banned, "книга выключает свои предыстории, список — по одной")
    ok("Мудрец" in B.notes(A.campaign_rules(cid)) and "Ravnica" in B.notes(A.campaign_rules(cid)), "ширма правил: предыстории названы")
ok("Предысторий под запретом: 13" in text(gm.get("/")), "панель Мастера: сколько предысторий под запретом")
html = text(gm.get(f"/campaign/{cid}/edit"))
ok(not on("rb_bg", "sage") and on("rb_bg", "acolyte") and on("rb_bg", "azorius_functionary"), "настройки: снятая предыстория без галочки, выключенная книгой — с ней")
page = text(pl.get("/character/new"))
ok('"bgs_banned": [' in page and "bgOff(b.id)" in page, "конструктор получает выключенные предыстории")
x("DELETE FROM characters WHERE campaign_id = ? AND owner_id = ?", (cid, seed.uid["pl"]))
x("DELETE FROM zero_slip WHERE cid = ?", (cid,))
new = dict(new, race="human", subrace="standard")
r = post("/character/new", new)
ok("Мастер выключил эту предысторию в кампании: Мудрец" in text(r) and not q("SELECT 1 FROM characters WHERE owner_id = ?", (seed.uid["pl"],)), "игрок: выключенная предыстория не проходит")
hero = max(r["id"] for r in q("SELECT id FROM characters")) + 1       # герой, выбравший предысторию до запрета
x("INSERT INTO characters (id, campaign_id, owner_id, name, data, created_at, updated_at, updated_by, approval) VALUES (?, ?, ?, 'Давний', '{}', ?, ?, 1, 'approved')",
  (hero, cid, seed.uid["pl"], A.now(), A.now()))
put(**{"class": "fighter", "level": 1})
probs, _ = view()
ok([t["level"] for t in probs if t["text"] == B.BG_PROBLEM + ": Мудрец"] == ["warn"] and RL.is_rule(B.BG_PROBLEM + ": Мудрец"), "чек: выбранная раньше предыстория помечена")
r = post(f"/character/{hero}/edit", dict(data_of(hero), backstory="Ещё строка"))
ok(data_of(hero)["background"] == "sage" and data_of(hero).get("backstory") == "Ещё строка", "лист с выбранной раньше предысторией сохраняется")
page = text(pl.get("/ref/backgrounds"))
ok(re.search(r'data-off>\s*<a href="/ref/backgrounds/sage"', page) and "выключил эту предысторию" in text(pl.get("/ref/backgrounds/sage"))
   and "выключил эту предысторию" not in text(pl.get("/ref/backgrounds/acolyte")), "справочник: выключенная предыстория помечена")
x("INSERT INTO ref_edits (kind, rid, own, data, rev, created_at, updated_at) SELECT 'background', 'my-9', 1, ?, COALESCE(MAX(rev), 0) + 1, ?, ? FROM ref_edits",
  (json.dumps({"name": "Мой мудрец", "like": "sage"}), A.now(), A.now()))
with A.app.test_request_context():
    HB.sync(A.get_db())
save(books=BOOKS, bgs=BGS)
with A.app.test_request_context():
    ok(A.campaign_rules(cid)["bgs_banned"] == set(BGS), "выключены все книги — своя предыстория осталась")
ok(B.parse('{"books": ["scag"], "races": [], "subs": [], "v": 2}')["bgs"] == set(), "настройка, сохранённая до предысторий, читается")

# ---------------------------------------------------------------- черты
count = {b["id"]: b["feats"] for k in ("rb_books", "rb_fan") for b in p[k]}
ok(sum(count.values()) == len(FEATS) and (count["phb"], count["tce"], count["xge"], count["bgg"]) == (42, 15, 15, 8), "каждая черта отнесена к книге")
save(books=["tce", "bgg"], feats=["lucky"])
with A.app.test_request_context():
    rules = A.campaign_rules(cid)
    ok(len(rules["feats_banned"]) == 24 and {"crusher", "rune_shaper", "lucky"} <= rules["feats_banned"] and "alert" not in rules["feats_banned"] and "Везунчик" in B.notes(rules).replace(D.FEATS_BY_ID["lucky"]["name"], "Везунчик"),
       "книга выключает свои черты, список — по одной; ширма их называет")
ok("Черт под запретом: 24" in text(gm.get("/")), "панель Мастера: сколько черт под запретом")
html = text(gm.get(f"/campaign/{cid}/edit"))
ok(not on("rb_feat", "lucky") and on("rb_feat", "alert") and on("rb_feat", "crusher"), "настройки: снятая черта без галочки, выключенная книгой — со своей")
fighter = {"class": "fighter", "level": 4, "subclass": "champion", "background": "sage", "choices": {"fstyle": ["defense"]}}
put(**fighter, feats=["lucky"])
x("UPDATE characters SET approval = 'draft' WHERE id = ?", (hero,))
ok([t["level"] for t in view()[0] if t["text"] == f"{B.FEAT_PROBLEM}: {D.FEATS_BY_ID['lucky']['name']}"] == ["warn"] and RL.is_rule(B.FEAT_PROBLEM + ": x"), "чек: взятая раньше черта помечена, решает Мастер")
r = post(f"/character/{hero}/edit", dict(data_of(hero), backstory="С чертой"))
ok(data_of(hero)["feats"] == ["lucky"] and data_of(hero).get("backstory") == "С чертой", "лист с взятой раньше чертой сохраняется")
r = post(f"/character/{hero}/edit", dict(data_of(hero), feats=["lucky", "crusher"]))
ok("Мастер выключил эту черту в кампании: Крушитель" in text(r) and data_of(hero)["feats"] == ["lucky"], "игрок: выключенную черту не взять и прямым запросом")
with A.app.test_request_context():
    rules = A.campaign_rules(cid)
    giant = next(b for b in D.BACKGROUNDS if "strike_of_the_giants" in (b.get("feats") or []))["id"]
    ok(B.feats_closed(rules, {"background": giant, "feats": ["strike_of_the_giants", "crusher"]}) == ["crusher"], "черту своей предыстории запрет не трогает")
put(**dict(fighter, level=3), feats=[])
lid = x("INSERT INTO levelups (campaign_id, character_id, from_level, created_at) VALUES (?, ?, 3, ?)", (cid, hero, A.now()))
page = text(pl.get(f"/levelup/{lid}"))
ok('<option value="alert"' in page and '<option value="crusher"' not in page and '<option value="lucky"' not in page, "повышение уровня: выключенных черт в списке нет")
r = pl.post(f"/levelup/{lid}", data={"csrf_token": pl.t, "hp_mode": "avg", "asi_mode": "feat", "feat": "crusher", "feat_asi": "str", "rules_ack": "1", "defer_choices": "1"})
ok("Мастер выключил эту черту" in text(r) and data_of(hero)["level"] == 3, "и прямым запросом при повышении не взять")
page = text(pl.get("/character/new"))
ok('"feats_banned": [' in page and "featOff(f.id)" in page, "конструктор получает выключенные черты")
ok(re.search(r'data-off>\s*<a href="/ref/feats/lucky"', text(pl.get("/ref/feats"))) and "выключил эту черту" in text(pl.get("/ref/feats/lucky"))
   and "выключил эту черту" not in text(pl.get("/ref/feats/alert")), "справочник: выключенная черта помечена")

save()
ok(stored() == "", "всё снова включено — следов нет")
# ---------------------------------------------------------------- класс целиком
save(classes=["fighter", "bard"])
with A.app.test_request_context():
    rules = A.campaign_rules(cid)
    ok(rules["classes_banned"] == {"fighter", "bard"} and "отдельные классы: Бард, Воин" in B.notes(rules) and not rules["subs_closed"], "класс выключается сам, подклассы ни при чём")
ok("Классов под запретом: 2" in text(gm.get("/")), "панель Мастера: сколько классов под запретом")
html = text(gm.get(f"/campaign/{cid}/edit"))
ok(not on("rb_class", "fighter") and on("rb_class", "rogue"), "настройки: снятый класс без галочки")
put(**dict(fighter, level=3), feats=[])
ok([t["level"] for t in view()[0] if t["text"] == f"{B.CLASS_PROBLEM}: Воин"] == ["warn"] and RL.is_rule(B.CLASS_PROBLEM + ": x"), "чек: взятый раньше класс помечен, решает Мастер")
r = post(f"/character/{hero}/edit", dict(data_of(hero), backstory="Прежний воин"))
ok(data_of(hero).get("backstory") == "Прежний воин", "лист с прежним классом сохраняется")
r = post(f"/character/{hero}/edit", dict(data_of(hero), **{"class": "bard", "subclass": "", "choices": {}}))
ok("Мастер выключил этот класс в кампании: Бард" in text(r) and data_of(hero)["class"] == "fighter", "игрок: выключенный класс не взять и прямым запросом")
page = text(pl.get("/character/new"))
ok('"classes_banned": ["bard", "fighter"]' in page and "classOff(c.id)" in page, "конструктор получает выключенные классы")
from turntables import levelup_view, zero_flow
with A.app.test_request_context():
    rules = A.campaign_rules(cid)
    cards = levelup_view.class_cards(A.get_character(hero), "free", "bard", rules["classes_banned"])
    ok(cards["cid"] == "fighter" and "bard" not in json.dumps(cards["rest"] if "rest" in cards else cards, ensure_ascii=False, default=str), "повышение: выключенный класс вторым не взять, свой растёт дальше")
    names = [c["id"] for c in zero_flow.options(rules)["class"]]
    ok("bard" not in names and "rogue" in names, "записки нулевой сессии: выключенных классов нет")
page = text(gm.get(f"/ref/classes?c={cid}"))
ok(re.search(r"data-off[^>]*>(?:(?!</li>).)*Бард", page, re.S), "справочник: выключенный класс с отметкой")
save()
ok(not json.loads(stored() or "{}").get("classes"), "включили обратно")
print("ALL OK")
