"""Ссылки в текстах на справочник (turntables/ref_links.py): заклинания, классы, подклассы, расы, существа.
Правильные ссылки есть; на общие слова («свет», «щит», «воин», «человек») и на чужие значения названий — нет;
на саму страницу и повторы в абзаце — нет; существа бестиария, скрытое и черновики игроку не раскрываются."""
import json
import re

from common import *  # noqa: F401,F403
import seed  # noqa: F401
from turntables import dnd_data as D
from turntables import ref_links as RL

gm = seed.gm
pl = client("pl", create=False)


def links(text, here=(), gm_view=True):
    """[(кусок, вид, id)] ссылок в простом тексте."""
    with A.app.test_request_context():
        return [(p, t["key"][0], t["key"][1], t["url"]) for p, t in RL.Linker(here, gm=gm_view).plain_segments(text) if t]


def ids(text, **kw):
    return [(k, i) for _, k, i, _ in links(text, **kw)]


def page_links(html):
    return re.findall(r'<a class="ref-link[^"]*" href="([^"]+)" title="([^"]+)" data-ref-link>(.*?)</a>', html, re.S)


def text(r):
    return r.get_data(as_text=True)


# ---------------------------------------------------------------- 1. английское в скобках — точно
L = links("Вы можете наложить огненный шар [fireball] или свет [light], а щит [shield] — реакцией.")
ok([(p, k, i) for p, k, i, _ in L] == [("огненный шар [fireball]", "spell", "fireball"), ("свет [light]", "spell", "light"),
                                       ("щит [shield]", "spell", "shield")], "«название [english]» — ссылка, даже у «света» и «щита»")
ok(L[0][3] == "/ref/spells/fireball", "ссылка ведёт в справочник")
ok(ids("заклинание Отилюков упругий шар [Оtiluke’s resilient sphere] и Эвардовы чёрные щупальца [Evard’s black tentackles]")
   == [("spell", "resilient-sphere"), ("spell", "black-tentacles")], "опечатки в английском (кириллица, лишняя буква) — не помеха")

# ---------------------------------------------------------------- 2. общие слова — без ссылок
plain = ("Свет падает на щит, тьма сгущается. Воин и плут идут к волшебнику, человек несёт огонь. "
         "Сон, туман и тишина. Монах читает. Знак на двери, врата открыты.")
ok(ids(plain) == [], "обычные слова («свет», «щит», «тьма», «воин», «плут», «человек», «монах», «знак»…) — не ссылки")
ok(ids("яркий «свет» и «щит» над входом, «тьма» вокруг") == [], "общие слова даже в кавычках — не ссылки")
ok(ids("на вас действует заклинание «щит»") == [("spell", "shield")], "после слова «заклинание» — ссылка")

# ---------------------------------------------------------------- 3. кавычки и «заклинание …» без скобок
ok(ids("Потратьте 3 заряда, чтобы наложить из неё заклинание «огненный шар» (Сл спасброска 15).") == [("spell", "fireball")],
   "палочка: «огненный шар» в кавычках")
ok(ids("Двери закрыты заклинанием волшебный замок, окна — нет.") == [("spell", "arcane-lock")], "«заклинанием волшебный замок» — многословное")
ok(ids("Когда вы используете своё «Дыхание дракона», вы можете…") == [], "«Дыхание дракона» монаха — умение, не заклинание")
ok(ids("Вы накладываете заклинание «Дыхание дракона».") == [("spell", "dragons-breath")], "а с явным «заклинание» — заклинание")
staff = ("Удар молнии. Вы можете действием выпустить молнию.\nРаскат грома. Вы можете действием издать раскат.\n"
         "Гром и молния. Вы можете использовать «Удар молнии» и «Раскат грома» одновременно.")
with A.app.test_request_context():
    ok("data-ref-link" not in str(RL.Linker(gm=True).html(staff)), "свойство посоха «Раскат грома» — не заговор «Раскат грома»")

# ---------------------------------------------------------------- 4. классы — только в явном контексте
ok(ids("Требование: 9-й уровень колдуна") == [("class", "warlock")], "«уровень колдуна» — класс")
ok(ids("выберите заговор из списка заклинаний барда, друида или жреца") == [("class", "bard"), ("class", "druid"), ("class", "cleric")],
   "перечисление после «списка заклинаний» — все классы")
ok(ids("Количество уровней в классе Воин (если есть)") == [("class", "fighter")], "«в классе Воин»")
ok(ids("Пример. Воин с длинным мечом атакует, плут выходит из-за колонны, а волшебник смотрит.") == [], "просто «воин», «плут» — не класс")
ok(ids("Таблица «Бард» показывает, сколько заговоров") == [("class", "bard")], "«таблица «Бард»» — класс")

# ---------------------------------------------------------------- 5. подклассы
L = links("Описание: см. архетип следопыта «повелитель зверей».")
ok([(k, i) for _, k, i, _ in L] == [("sub", "ranger/beastmaster")] and L[0][3] == "/ref/classes/ranger#sub-beastmaster",
   "«архетип следопыта «повелитель зверей»» — подкласс, ссылка раскрывает его на странице класса")
ok(ids("Монахи Пути тени двигаются бесшумно, жрецы Домена жизни лечат.") == [("sub", "monk/shadow"), ("sub", "cleric/life")],
   "«Пути тени», «Домена жизни» — с заглавной, в падеже")
ok(("sub", "rogue/shadow") not in ids("В бою помогает «Тень»."), "архетипы homebrew ссылками не становятся")
ok(ids("совершите бросок по таблице «Дикая магия»") == [], "«Дикая магия» варвара — таблица, а не подкласс чародея")
ok(ids("Нежить, Исчадие и Вор бродят во тьме. Это путь тени.") == [], "однословные подклассы и строчное «путь тени» — без ссылок")
ok(ids("Потусторонний покровитель «Исчадие» дарует силы.") == [("sub", "warlock/fiend")], "«покровитель «Исчадие»» — подкласс")
L = links("жрецы Домена жизни лечат", here={("class", "cleric")})
ok(L and L[0][3] == "#sub-life", "на странице того же класса — ссылка внутри страницы")
ok(links("жрецы Домена жизни лечат", here={("class", "cleric"), ("sub", "cleric/life")}) == [], "в тексте самого подкласса — без ссылки")

# ---------------------------------------------------------------- 6. расы
tbl = "к100\tРаса\n\n05-13\tДварф, холмовой\n\n14-21\tДварф, горный\n\n77-96\tЧеловек\n\nРаса меняется, человек остаётся собой."
ok(ids(tbl) == [("race", "dwarf"), ("race", "human")], "таблица рас: «Дварф» один раз на таблицу, «Человек» в ячейке")
ok(ids("Человек и эльф идут к гному.") == [], "«человек», «эльф» в тексте — без ссылок")
ok(ids("Вы — «Тифлинг», и это видно.") == [("race", "tiefling")], "«Тифлинг» в кавычках — раса")

# ---------------------------------------------------------------- 7. один раз в абзаце, не на себя
ok(ids("огненный шар [fireball] и снова огненный шар [fireball]") == [("spell", "fireball")], "в абзаце — одна ссылка на название")
ok(ids("огненный шар [fireball]\nогненный шар [fireball]") == [("spell", "fireball")] * 2, "в новом абзаце — снова")
ok(ids("Как огненный шар [fireball], но больше.", here={("spell", "fireball")}) == [], "на свою страницу — без ссылки")

# ---------------------------------------------------------------- 8. существа — только Мастеру
ok(ids("Вы поднимаете зомби [zombie].") == [("monster", "zombie")], "Мастеру — существо бестиария")
with A.app.test_request_context():
    segs = RL.Linker(gm=False).plain_segments("Вы поднимаете зомби [zombie].")
ok(not any(t for _, t in segs) and "".join(p for p, _ in segs) == "Вы поднимаете зомби [zombie].", "игроку — текстом, без ссылки в закрытый бестиарий")
race = D.RACES_BY_ID["dwarf"]
race["hidden"] = True               # запись, скрытая Мастером
try:
    ok(ids(tbl, gm_view=False) == [("race", "human")] and ("race", "dwarf") in ids(tbl), "скрытая Мастером раса: игроку без ссылки, Мастеру — есть")
finally:
    race.pop("hidden", None)

# ---------------------------------------------------------------- 9. текст не теряется, тысячи ссылок
with A.app.test_request_context():
    L = RL.Linker(gm=True)
    n = 0
    for sp in D.SPELLS:
        for f in ("desc", "higher"):
            t = sp.get(f) or ""
            for line in t.split("\n"):
                L.para()
                segs = L.segments(line)
                assert "".join(p for p, _ in segs) == line, (sp["id"], line)
                n += sum(1 for _, x in segs if x)
ok(n >= 120, f"описания заклинаний: {n} ссылок, текст цел")

# ---------------------------------------------------------------- 10. страницы
h = text(gm.get("/ref/spells/animate-dead?frag=1"))
ok('href="/bestiary/m/srd:zombie"' in h, "Мастеру: «Оживление мёртвых» → зомби в бестиарии")
h = text(pl.get("/ref/spells/animate-dead?frag=1"))
ok("/bestiary/m/" not in h and "зомби [zombie]" in h, "игроку: существо названо, ссылки в бестиарий нет")
h = text(pl.get("/ref/classes/cleric?frag=1"))
L = page_links(h)
ok(len(L) >= 50 and not any(u.split("#")[0] == "/ref/classes/cleric" for u, _, _ in L), f"жрец: {len(L)} ссылок, на себя — ни одной")
ok('id="sub-life"' in h and not re.search(r"<summary>(?:(?!</summary>).)*data-ref-link", h, re.S)
   and not re.search(r'<h2 class="ref-title">(?:(?!</h2>).)*<a ', h, re.S), "у подклассов — якоря; в заголовках и summary ссылок нет")
h = text(pl.get("/ref/gear/staff-of-power?frag=1"))
ok('href="/ref/spells/fireball"' in h and 'href="/ref/spells/lightning-bolt"' in h, "посох силы: заклинания из списка — ссылки")
h = text(pl.get("/ref/gear/staff-of-thunder-and-lightning?frag=1"))
ok("data-ref-link" not in h, "посох грома и молнии: свои свойства — без ссылок")
h = text(pl.get("/ref/options/invocation/ascendant_step?frag=1"))
ok('href="/ref/classes/warlock"' in h and 'href="/ref/spells/levitate"' in h, "воззвание: «уровень колдуна» и заклинание — ссылки")
h = text(pl.get("/ref/spells/reincarnate?frag=1"))
ok(h.count('href="/ref/races/elf"') == 1 and 'href="/ref/races/tiefling"' in h, "«Реинкарнация»: расы таблицы — по одной ссылке")
h = text(gm.get("/spell/forcecage"))
ok('href="/ref/spells/dispel-magic"' in h and 'href="/ref/spells/forcecage"' not in h, "страница заклинания: ссылки, без ссылки на себя")
h = text(gm.get("/bestiary/m/srd:mage?frag=1"))
ok('href="/ref/spells/fireball"' in h and 'href="/ref/classes/wizard"' in h, "статблок мага: заклинания и «заклинания волшебника»")
ok('href="/ref/spells/find-familiar"' in h and not any(u == "/bestiary/m/srd:mage" for u, _, _ in page_links(h)),
   "в заметках статблока — тоже ссылки; на себя — нет")
r = gm.get("/bestiary/print?ref=srd:mage")
ok(r.status_code == 200 and "data-ref-link" not in text(r), "статблоки на печать — без ссылок")
r = gm.get("/ref/classes/cleric/print")
ok(r.status_code == 200 and "data-ref-link" not in text(r), "при печати — без ссылок")

# ---------------------------------------------------------------- 12. лист героя: ссылки и окно; своё — без ссылок
hid = seed.char("Брат Ансельм", seed.uid["pl"], {"class": "cleric", "subclass": "life", "level": 10, "race": "dwarf",
                                                 "subrace": "hill", "background": "acolyte"})
r = pl.get(f"/character/{hid}")
h = text(r)
urls = [u for u, _, _ in page_links(h)]
ok(r.status_code == 200 and "/ref/spells/cure-wounds" in urls and "/ref/spells/revivify" in urls,
   "на листе — ссылки на заклинания из умений")
ok(not any(u.startswith(("/ref/classes/cleric", "/ref/races/dwarf")) for u in urls), "на свой класс, подкласс и расу — нет")
ok('id="ref-peek"' in h and "ref-peek.js" in h and "reference.css" in h, "на листе есть окно справочника")
ok(not re.search(r"<(h\d|summary|b)\b[^>]*>(?:(?!</\1>).)*data-ref-link", h, re.S), "в заголовках листа — без ссылок")
druid = seed.char("Ивовый", seed.uid["pl"], {"class": "druid", "subclass": "land", "level": 10, "race": "human"})
ok("/bestiary/" not in text(pl.get(f"/character/{druid}")) and "/bestiary/m/srd:wolf" in text(gm.get(f"/character/{druid}")),
   "существа на листе — только Мастеру")
ok(RL.hero_own({"cls": {"id": "cleric"}, "subclass": {"id": "life"}, "race": {"id": "dwarf"}})
   == ["class:cleric", "sub:cleric/life", "race:dwarf"] and RL.hero_own({}) == [], "своё героя")
with A.app.test_request_context():
    def sub_url(anchors):
        return [t["url"] for _, t in RL.Linker({("class", "cleric"), ("sub", "cleric/life")}, gm=True, anchors=anchors)
                .plain_segments("Как у Домена войны.") if t]
    ok(sub_url(True) == ["#sub-war"] and sub_url(False) == ["/ref/classes/cleric#sub-war"],
       "на листе подкласс своего класса — полной ссылкой, не якорем")
    tpl = A.app.jinja_env.from_string('{% from "_macros.html" import rules_block %}{{ rules_block(t) }}|{{ rules_block(t, links=[]) }}')
    plain, linked = tpl.render(t="Вы можете наложить лечение ран [cure wounds].").split("|")
    ok("data-ref-link" not in plain and "data-ref-link" in linked,
       "rules_block без links — без ссылок (окно повышения уровня: текст внутри <label>)")

# ---------------------------------------------------------------- 13. экран создания: места ссылок с /ref/links.json
h = text(pl.get("/character/new"))
ok('id="ref-peek"' in h and "/ref/links.json" in h and "ref_monsters" not in h and "spellLinks" not in h,
   "экран создания: окно справочника и общие ссылки вместо старых «по скобкам»")
j = pl.get("/ref/links.json?k=race:tiefling-nine").get_json()["links"]
tief = next(r for r in D.client_data()["races"] if r["id"] == "tiefling-nine")
texts = {RL.text_key(t): t for t in RL._strings(tief, [])}
spans = [(texts[k][a:b], tag) for k, marks in j.items() if k in texts for a, b, tag in marks]
ok(len(spans) >= 10 and len(spans) == sum(len(m) for m in j.values()), "ключи текстов совпадают с текстами расы")
ok(any("Очарование личности" in s and 'href="/ref/spells/charm-person"' in tag for s, tag in spans),
   "места ссылок указывают ровно на название в тексте")
ok(RL.text_key("Ёж и «ёлка»") == RL.text_key("Ёж и «ёлка»") != RL.text_key("Ёж и «ёлки»"), "ключ текста")
ok(pl.get("/ref/links.json?k=spell:animate-dead").get_json()["links"] == {}
   and "srd:zombie" in json.dumps(gm.get("/ref/links.json?k=spell:animate-dead").get_json()), "существа — только Мастеру")
ok(pl.get("/ref/links.json?k=race:nope").get_json() == {"links": {}} and pl.get("/ref/links.json").get_json() == {"links": {}},
   "неизвестная запись — пусто")
ok(A.app.test_client().get("/ref/links.json?k=race:tiefling-nine").status_code in (302, 401), "без входа — нет")

# ---------------------------------------------------------------- 11. черновик своего заклинания — не ссылается
FORM = {"name": "Ледяной шар", "level": "3", "school": "Воплощение", "time": "1 действие", "range": "150 фт.",
        "duration": "Мгновенная", "v": "1", "s": "1", "desc": "Шар холода взрывается в точке.",
        "save": "dex", "half": "1", "dmg": "8к6", "dt": "cold", "up": "1к6", "shape": "sphere", "ft": "20",
        "access": "classes", "classes": ["wizard"], "status": "draft"}
r = gm.post("/spells/my/new", data=dict(FORM, csrf_token=gm.t))
ok(r.status_code == 302 and "own-1" in D.SPELLS_BY_ID, "черновик своего заклинания сохранён")
pl.get("/")                         # запрос подмешивает свои заклинания
ok(ids("Наложите заклинание «Ледяной шар».") == [], "черновик — без ссылки (его видит только Мастер)")
r = gm.post("/spells/my/new", data=dict(FORM, name="Тёмный шёпот", status="ready", csrf_token=gm.t))
pl.get("/")
ok(ids("Наложите заклинание «Тёмный шёпот».") == [("spell", "own-2")], "готовое своё — ссылка по названию в кавычках")
print("ALL OK")
