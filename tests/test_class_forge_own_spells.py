"""Своё заклинание Мастера в мастерской классов (CS-16). Умения классов называют заклинание по-английски, а у своего
английского названия нет: оно предлагалось в подборе, но не действовало. Теперь оно находится по своему названию —
в части «Заклинания» любым способом, в «Расширенном списке», в списке заклинаний магии класса и в «Прибавке к заклинаниям»."""
from forge_kit import *
from turntables import forge_rules as FR, spell_adds as SA

FORM = {"name": "Искра рун", "level": "1", "school": "Воплощение", "time": "1 действие", "range": "60 фт.", "duration": "Мгновенная", "v": "1", "s": "1",
        "desc": "Искра бьёт цель. Спасбросок Ловкости.", "save": "dex", "half": "1", "dmg": "2к6", "dt": "fire", "up": "1к6",
        "access": "gift", "status": "ready"}
SHOW = "--show" in sys.argv


def own_post(url, **form):
    return gm.post(url, data=dict(form, csrf_token=gm.t))


def hero(rid, lvl=5, **kw):
    gm.get("/ref/forge")                        # перед запросом справочник и свои классы свежие
    with A.app.test_request_context():
        return D.compute(A.clean_character_data({"race": "human", "class": rid, "level": lvl, "background": "sage", "abilities_base": AB, "subclass": "", **kw}))


def spells(calc):
    return {s["name"]: s for s in calc["spells"]}


def way_kinds(sp):
    return [("счётчик" if w.get("res") else w.get("kind") or w["id"].split(":")[0]) for w in sp["ways"]]


n_base = len(D.SPELLS_BY_EN)
ok(own_post("/spells/my/new", **FORM).status_code == 302, "Мастер создаёт своё заклинание «Искра рун»")
gm.get("/ref/forge")
own = next(s for s in D.SPELLS if s["name"] == "Искра рун")
ok(own["en"] == "" and D.spell_by_en("Искра рун") is own and D.spell_by_en("искра рун") is own, "своё заклинание находится по своему названию")
ok(D.spell_by_en("Shield")["name"] == "Щит" and len(D.SPELLS_BY_EN) == n_base + 1, "книжные находятся как прежде, лишнего в поиске нет")
with A.app.test_request_context():
    ok(any(s["v"] == "Искра рун" for s in F.form_options()["spells"]), "мастерская предлагает своё заклинание в подборе")

# ---------- 1. часть «Заклинания»: каждый способ
for way, label in FR.SPELL_WAYS:
    v = klass(f"Страж {way}"[:40], feats=[feat(1, "Знание рун", b("spells", way=way, rows=[{"lvl": 1, "names": ["Искра рун", "Щит"]}]))])
    rid = save("class", v)
    got = spells(hero(rid))
    if SHOW:
        print("   ", way, {n: [(w["id"], w.get("res"), w.get("kind")) for w in s["ways"]] for n, s in got.items()}, [(s["tag"], s.get("source")) for s in got.values()])
    ok("Искра рун" in got and "Щит" in got, f"«{label}»: герой получает и своё заклинание, и книжное — {sorted(got)}")
    mine, book = got["Искра рун"], got["Щит"]
    ok(way_kinds(mine) == way_kinds(book) and mine["ways"], f"«{label}»: способы у своего те же, что у книжного — {way_kinds(mine)} / {way_kinds(book)}")
    ok(mine["tag"] == book["tag"] and mine.get("source") == book.get("source"), f"«{label}»: подпись источника та же — {mine.get('source')!r}")

# ---------- 2. «Расширенный список» и список заклинаний магии класса
wiz = magic("full", ability="int", prep="known", cantrips={"by": [[1, 2]]}, known={"by": [[1, 4]]}, lists=["wizard"])
rid = save("class", klass("Страж расширенный", magic=wiz, feats=[feat(1, "Знание рун", b("expanded", rows=[{"lvl": 1, "names": ["Искра рун"]}]))]))
ok(own["id"] in hero(rid)["expanded"], "«Расширенный список»: своё заклинание в нём есть")
rid = save("class", klass("Страж со списком", magic=dict(wiz, lists=[], add=["Искра рун", "Щит"])))
gm.get("/ref/forge")
own = next(s for s in D.SPELLS if s["name"] == "Искра рун")
ok(rid in own["classes"] and rid in D.spell_by_en("Shield")["classes"], "добавленное в список класса своё заклинание — в списке этого класса")
rid2 = save("class", klass("Страж без искры", magic=dict(wiz, lists=["wizard"], drop=["Искра рун"])))
gm.get("/ref/forge")
ok(rid2 not in next(s for s in D.SPELLS if s["name"] == "Искра рун")["classes"], "убранное из списка — не в списке")

# ---------- 3. «Прибавка к заклинаниям» только этим заклинаниям
rid = save("class", klass("Страж с прибавкой", feats=[feat(1, "Знание рун", b("spells", way="always", rows=[{"lvl": 1, "names": ["Искра рун", "Огненный снаряд"]}]),
                                                           b("sadd", to="damage", n={"k": "n", "plus": 3}, names=["Искра рун"], name="Жар рун"))]))
calc = hero(rid)
own = next(s for s in D.SPELLS if s["name"] == "Искра рун")
bolt = next(s for s in D.SPELLS if s["name"] == "Огненный снаряд")
adds = lambda sp: [(r["name"], r["n"]) for r in SA.of_spell(calc, sp, {"dmg": "2к6", "dt": "fire", "save": "dex"})]          # noqa: E731
ok(adds(own) == [("Жар рун", 3)] and adds(bolt) == [], f"прибавка «только этим заклинаниям» действует на своё и не действует на остальные: {adds(own)} / {adds(bolt)}")

# ---------- 4. заклинание уходит в архив и возвращается; сайт цел
oid = q("SELECT id FROM own_spells")[0]["id"]
rid = save("class", klass("Страж архива", feats=[feat(1, "Знание рун", b("spells", way="long", rows=[{"lvl": 1, "names": ["Искра рун", "Щит"]}]))]))
ok(own_post(f"/spells/my/{oid}/status", to="archived").status_code == 302, "своё заклинание уходит в архив")
got = spells(hero(rid))
ok("Искра рун" not in got and "Щит" in got and D.spell_by_en("Искра рун") is None, "в архиве: герой его не получает, книжное остаётся, по названию оно не находится")
ok(own_post(f"/spells/my/{oid}/status", to="ready").status_code == 302 and "Искра рун" in spells(hero(rid)), "вернули в игру — у героя оно снова есть")
ok(gm.get("/ref/forge").status_code == 200 and gm.get(f"/ref/forge/{rid}").status_code == 200, "мастерская открывается")

# ---------- 5. лист героя своего класса: своё заклинание на нём есть, страницы открываются
wear(tor, **{"class": rid, "level": 5})
for url, what in (("", "лист героя"), ("/print", "печатный лист")):
    r = gm.get(f"/character/{tor['id']}{url}")
    ok(r.status_code == 200 and "Искра рун" in r.get_data(as_text=True), f"{what}: открывается, своё заклинание на нём есть")
ok("Искра рун" in spells(sheet(tor)["calc"]), "в расчёте листа оно тоже есть")
print("ALL OK")
