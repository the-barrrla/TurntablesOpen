"""Дары: чары, благословения и эпические дары «Руководства Мастера» 2014 и части для своих даров (turntables/boons.py).

Запись книги: key, kind (charm | blessing | epic), name, icon, line — что даёт в несколько слов, text — правило своими словами,
uses — (сколько, когда вернётся: none | short | long | week) или None, gone — применения кончились, дар исчез, days — срок,
pick — что в даре выбирают ({"k": вид, "t": подпись}), hand — что остаётся за столом: сайт этого не считает,
fx(b) — эффекты в том же виде, что у умений класса (class_options.merge_fx); b — вручённый дар: name, res (ключ счётчика), pick.
Числа, которых у умений класса не бывает, — в nums(b): ab {характеристика: (плюс, потолок)}, hp, ac, save, slot9, walk, feat.
"""
from turntables.subclasses_data import ACT, FX, REACT, STANCE

KINDS = {"charm": "Чары", "blessing": "Благословение", "epic": "Эпический дар"}
KINDS_MANY = {"charm": "Чары", "blessing": "Благословения", "epic": "Эпические дары"}
KIND_NOTE = {"charm": "Тратятся и исчезают", "blessing": "Остаются, пока даритель не заберёт", "epic": "Для героя 20 уровня"}
KIND_ICON = {"charm": "u-spell", "blessing": "u-sun", "epic": "u-crown"}
GIVERS = (("god", "Бог"), ("spirit", "Дух"), ("faction", "Фракция"), ("place", "Место"), ("other", "Другое"))
GIVER_ICON = {"god": "u-sun", "spirit": "u-leaf", "faction": "u-crest", "place": "u-ruins", "other": "u-magic"}
AB = (("str", "Сила"), ("dex", "Ловкость"), ("con", "Телосложение"), ("int", "Интеллект"), ("wis", "Мудрость"), ("cha", "Харизма"))
AB_IN = {"str": "Силы", "dex": "Ловкости", "con": "Телосложения", "int": "Интеллекта", "wis": "Мудрости", "cha": "Харизмы"}
RESET = {"none": "не возвращаются", "short": "после любого отдыха", "long": "после долгого отдыха", "week": "через 7 дней"}
DTS = (("acid", "кислота"), ("cold", "холод"), ("fire", "огонь"), ("force", "силовое поле"), ("lightning", "электричество"), ("necrotic", "некротический"),
       ("poison", "яд"), ("psychic", "психический"), ("radiant", "излучение"), ("thunder", "звук"), ("bludg", "дробящий"), ("pierce", "колющий"), ("slash", "рубящий"))
PLANES = ("Астральный план", "Эфирный план", "Страна фей", "Царство теней", "План воздуха", "План земли", "План огня", "План воды", "Арборея", "Аркадия",
          "Асгард", "Бездна", "Биопия", "Гадес", "Геенна", "Девять преисподних", "Звериные земли", "Карцери", "Лимбо", "Механус", "Пандемониум",
          "Семь небес", "Элизиум", "Ахерон", "Внешние земли")
MAGIC = "преимущество против заклинаний и магических эффектов"


def R(b, n, reset="none"):
    """Счётчик применений. Неделю считают часы мира (boons.py), отдых её не возвращает."""
    return {"res": [(b.res, b.name, n, "none" if reset == "week" else reset)]}


def spell(en, *ways, note=""):
    return {"spells": {1: [en]}, "spells_cast": {en: list(ways)}, **({"spells_note": note} if note else {})}


def paid(b, n=1, **kw):
    return dict(res=b.res, n=n, **kw)


def one(b, n=1):
    return dict(res=b.res, n=n)


BOOK = [
    # ---------------- чары ----------------
    dict(key="vitality", kind="charm", name="Чары живучести", icon="u-heart", line="Снять истощение, болезни и яды",
         text="Действием получить эффект зелья живучести: истощение, болезни и яды уходят, сутки кости хитов лечат на максимум.", uses=(1, "none"), gone=True,
         hand="сутки за кость хитов вписывайте максимум; болезнь снимет Мастер, сайт ему напомнит",
         fx=lambda b: FX(R(b, 1), ACT(b.res, b.name, econ="action", effect="none", cure="poisoned", exh=-6, self=1, note="на себя; сутки кости хитов лечат на максимум", **one(b)))),
    dict(key="slaying", kind="charm", name="Чары убийцы", icon="u-combat", line="Меч становится убийцей великанов или драконов", days=9,
         text="Один меч героя девять дней служит убийцей драконов или убийцей великанов: +1 к атаке и урону и добавка по своему врагу.",
         pick={"k": "slayer", "t": "Меч и враг"}, fx=lambda b: {}),
    dict(key="heroism", kind="charm", name="Чары героизма", icon="u-flag", line="10 временных хитов и Благословение на час",
         text="Действием получить эффект зелья героизма: на час 10 временных хитов и +1к4 к атакам и спасброскам. Удерживать вниманием не нужно.", uses=(1, "none"), gone=True,
         fx=lambda b: FX(R(b, 1), ACT(b.res, b.name, econ="action", effect="temp", dice="10", self=1, note="на себя", **one(b),
                                      tmark={"k": "die", "t": "Героизм (+к4)", "die": "к4", "scope": "atk-save", "rounds": 600}))),
    dict(key="darkvision", kind="charm", name="Чары тёмного зрения", icon="u-eye", line="«Тёмное зрение» 3 раза", text="Действием наложить «Тёмное зрение» без ячейки и компонентов.",
         uses=(3, "none"), gone=True, fx=lambda b: FX(R(b, 3), spell("Darkvision", paid(b)))),
    dict(key="feather", kind="charm", name="Чары падения пёрышком", icon="u-fly", line="Падение без урона, 10 дней", days=10,
         text="Десять дней герой падает на 60 футов в раунд и не получает урона от падения.", hand="урон от падения не вносите",
         watch="урон от падения не считается", fx=lambda b: {}),
    dict(key="animals", kind="charm", name="Чары призыва животных", icon="u-leaf", line="«Призыв животных» 3 раза", text="Действием наложить «Призыв животных» 3 кругом без ячейки и компонентов.",
         uses=(3, "none"), gone=True, fx=lambda b: FX(R(b, 3), spell("Conjure Animals", paid(b)))),
    dict(key="restoration", kind="charm", name="Чары восстановления", icon="u-potion", line="6 зарядов: Высшее восстановление 4, Малое 2",
         text="Шесть зарядов. Действием наложить «Высшее восстановление» за 4 заряда или «Малое восстановление» за 2.", uses=(6, "none"), gone=True,
         fx=lambda b: FX(R(b, 6), {"spells": {1: ["Greater Restoration", "Lesser Restoration"]},
                                   "spells_cast": {"Greater Restoration": [paid(b, 4)], "Lesser Restoration": [paid(b, 2)]}})),
    # ---------------- благословения ----------------
    dict(key="health", kind="blessing", name="Благословение здоровья", icon="u-heart", line="Телосложение +2, до 22", text="Телосложение растёт на 2, но не выше 22.",
         nums=lambda b: {"ab": {"con": (2, 22)}}),
    dict(key="protection", kind="blessing", name="Благословение защиты", icon="u-shield", line="+1 к КД и спасброскам", text="Бонус +1 к КД и ко всем спасброскам.",
         fx=lambda b: {"check_add": {"sv:*": 1}}, nums=lambda b: {"ac": 1, "save": 1}),
    dict(key="wound", kind="blessing", name="Благословение затягивающихся ран", icon="u-heart", line="Умирая, стабилизируетесь; кости хитов вдвое",
         text="Если герой умирает в начале своего хода, он стабилизируется. Потраченная кость хитов лечит вдвое больше.",
         nums=lambda b: {"hd2": True}, fx=lambda b: {}),
    dict(key="understanding", kind="blessing", name="Благословение понимания", icon="u-eye", line="Мудрость +2, до 22", text="Мудрость растёт на 2, но не выше 22.",
         nums=lambda b: {"ab": {"wis": (2, 22)}}),
    dict(key="magic_resist", kind="blessing", name="Благословение сопротивления магии", icon="u-magic", line="Преимущество на спасброски от магии",
         text="Преимущество на спасброски от заклинаний и других магических эффектов.", fx=lambda b: {"notes": {"sv:*": MAGIC}}),
    dict(key="weapon", kind="blessing", name="Благословение улучшения оружия", icon="u-combat", line="Своё оружие становится магическим +1",
         text="Одно немагическое оружие героя становится магическим с бонусом +1, пока им владеет он.", pick={"k": "weapon", "t": "Оружие"}, fx=lambda b: {}),
    dict(key="valhalla", kind="blessing", name="Благословение Валгаллы", icon="u-users", line="Призвать духов-воинов раз в 7 дней",
         text="Действием призвать духов воинов, как серебряным рогом Валгаллы: 2к4 + 2 берсерка в 60 футах на час. Снова — через 7 дней.", uses=(1, "week"),
         fx=lambda b: FX(R(b, 1, "week"), ACT(b.res, "Воины Валгаллы", econ="action", effect="none", band=1, roll=("2к4 + 2", "Сколько пришло"), auto=(4, 10),
                                              note="берсерки, уходят через час; ходите ими вы", **one(b)))),
    # ---------------- эпические дары ----------------
    dict(key="immortality", kind="epic", name="Дар бессмертия", icon="u-hourglass", line="Не стареет", text="Герой перестаёт стареть, состарить его нельзя, от старости он не умрёт.",
         hand="возраст в листе меняется вручную", watch="не стареет, состарить нельзя", fx=lambda b: {}),
    dict(key="prowess", kind="epic", name="Дар боевого мастерства", icon="u-combat", line="Промах рукопашной становится попаданием", uses=(1, "short"),
         text="Промахнулись рукопашной атакой оружием — считайте, что попали.",
         fx=lambda b: FX(R(b, 1, "short"), {"own_die": [{"key": b.res, "name": b.name, "what": "рукопашный промах станет попаданием",
                                                         "res": b.res, "on": ["atk:melee"], "hit": 1}]})),
    dict(key="storm", kind="epic", name="Дар рождённого бурей", icon="u-weather", line="Иммунитет к звуку и электричеству, «Волна грома»",
         text="Иммунитет к урону звуком и электричеством. «Волна грома» когда угодно, без ячейки и компонентов, Сл 15.", dc=("Thunderwave", 15),
         fx=lambda b: FX({"immune": [f"звук, электричество ({b.name})"]}, spell("Thunderwave", "free"))),
    dict(key="quick", kind="epic", name="Дар быстрого заклинания", icon="u-timer", line="Одно заклинание бонусным действием",
         text="Выберите своё заклинание 1–3 круга с временем «1 действие»: теперь его можно накладывать бонусным действием.", pick={"k": "quick", "t": "Заклинание"},
         fx=lambda b: {"boon_way": [{"spell": b.pick.get("spell"), "econ": "bonus", "id": "slot:" + b.res, "name": b.name}]}),
    dict(key="skill", kind="epic", name="Дар владения навыками", icon="u-feature", line="Владение всеми навыками", text="Герой владеет всеми навыками.", nums=lambda b: {"skills": True}),
    dict(key="recovery", kind="epic", name="Дар восстановления", icon="u-heart", line="Вернуть половину хитов", uses=(1, "long"),
         text="Бонусным действием вернуть хиты: половину максимума.",
         fx=lambda b: FX(R(b, 1, "long"), ACT(b.res, b.name, econ="bonus", effect="heal", dice="half_max", self=1, note="на себя", **one(b)))),
    dict(key="recall", kind="epic", name="Дар восстановления заклинаний", icon="u-spell", line="Заклинание без ячейки", uses=(1, "long"),
         text="Наложить любое известное или подготовленное заклинание без ячейки.",
         fx=lambda b: FX(R(b, 1, "long"), {"boon_way": [{"spell": "*", "res": b.res, "name": b.name}]})),
    dict(key="high_magic", kind="epic", name="Дар высшей магии", icon="u-magic", line="Ещё одна ячейка 9 круга", text="Ещё одна ячейка 9 круга, если хотя бы одна уже есть.",
         nums=lambda b: {"slot9": 1}),
    dict(key="perfect_health", kind="epic", name="Дар идеального здоровья", icon="u-potion", line="Не берут болезни и яды; преимущество на Телосложение",
         text="Иммунитет к болезням и ядам, преимущество на спасброски Телосложения.", fx=lambda b: {"immune": [f"болезни, яд ({b.name})"], "adv": {"sv:con": b.name}}),
    dict(key="truesight", kind="epic", name="Дар истинного зрения", icon="u-eye", line="Истинное зрение 60 футов", text="Истинное зрение в пределах 60 футов.",
         fx=lambda b: {"senses": [f"Истинное зрение 60 фт. ({b.name})"]}),
    dict(key="dimension", kind="epic", name="Дар межпространственного перемещения", icon="u-swirl", line="«Туманный шаг» без ячейки", uses=(1, "short"),
         text="Действием наложить «Туманный шаг» без ячейки и компонентов.", fx=lambda b: FX(R(b, 1, "short"), spell("Misty Step", paid(b, econ="action", note="действием")))),
    dict(key="undetect", kind="epic", name="Дар необнаружения", icon="u-eye-off", line="+10 к Скрытности, скрыт от прорицания",
         text="+10 к проверкам Скрытности. Школа прорицания и магические сенсоры героя не находят.", hand="о защите от прорицания сайт напоминает Мастеру",
         watch="прорицание и магические сенсоры его не находят",
         fx=lambda b: {"check_add": {"sk:stealth": 10}}),
    dict(key="irresistible", kind="epic", name="Дар неотразимого нападения", icon="u-combat", line="Урон проходит сквозь сопротивления", text="Урон героя не замечает сопротивления целей.",
         fx=lambda b: {"pierce": [{"when": "*", "name": b.name}]}),
    dict(key="peerless_aim", kind="epic", name="Дар несравненного прицела", icon="u-compass", line="+20 к дальнобойной атаке", uses=(1, "short"),
         text="Добавить +20 к одному своему броску дальнобойной атаки.",
         fx=lambda b: FX(R(b, 1, "short"), {"own_die": [{"key": b.res, "name": b.name, "flat": 20, "what": "+20 к дальнобойной атаке", "res": b.res, "on": ["atk:ranged"]}]})),
    dict(key="invincible", kind="epic", name="Дар неуязвимости", icon="u-shield", line="Урон из любого источника — 0", uses=(1, "short"),
         text="Получая урон из любого источника, снизить его до 0.",
         fx=lambda b: FX(R(b, 1, "short"), REACT(b.res, b.name, on="me", effect="evade", any=1, free=1, res=b.res, what="этот урон станет 0", say="урон 0"))),
    dict(key="night", kind="epic", name="Дар ночного духа", icon="u-moon", line="Невидимость в сумраке и темноте",
         text="В тусклом свете или темноте действием стать невидимым. Пропадает, как только герой совершит действие или реакцию.",
         hand="освещение сайт не знает; невидимость от действий без атаки снимите сами",
         watch="невидимость до действия или реакции, только в сумраке и темноте",
         fx=lambda b: STANCE(b.res, b.name, econ="action", cond="invisible", brk="cast", hold=1, rounds=None, note="в тусклом свете или темноте, до действия или реакции")),
    dict(key="fire", kind="epic", name="Дар огненной души", icon="u-flame", line="Иммунитет к огню, «Огненные ладони»",
         text="Иммунитет к урону огнём. «Огненные ладони» когда угодно, без ячейки и компонентов, Сл 15.", dc=("Burning Hands", 15),
         fx=lambda b: FX({"immune": [f"огонь ({b.name})"]}, spell("Burning Hands", "free"))),
    dict(key="planar", kind="epic", name="Дар путешествия по планам", icon="u-door", line="Уйти на выбранный план и вернуться", uses=(1, "short"),
         text="Действием наложить «Уход в иной мир» без ячейки и компонентов: только на себя, на выбранный план или с него домой.", pick={"k": "plane", "t": "План"},
         fx=lambda b: FX(R(b, 1, "short"), spell("Plane Shift", paid(b, note="только на себя: " + (b.pick.get("plane") or "выбранный план"))))),
    dict(key="freedom", kind="epic", name="Дар свободы", icon="u-run", line="Не удержать: вырваться действием", text="Преимущество на проверки против захвата. Действием снять с себя «схвачен» и «опутан».",
         fx=lambda b: FX({"notes": {"sk:athletics": "преимущество против захвата", "sk:acrobatics": "преимущество против захвата"}},
                         ACT(b.res, "Вырваться", econ="action", effect="none", cure="grappled,restrained", self=1, note="на себя"))),
    dict(key="speed", kind="epic", name="Дар скорости", icon="u-dash", line="+30 футов, Рывок или Отход бонусным", uses=(1, "short"),
         text="Скорость ходьбы больше на 30 футов. Бонусным действием — Рывок или Отход.",
         fx=lambda b: FX(R(b, 1, "short"), {"speed": 30}, ACT(b.res, "Рывок или Отход", econ="bonus", effect="none", note="бонусным действием", **one(b))), nums=lambda b: {"walk": 30}),
    dict(key="resilience", kind="epic", name="Дар сопротивления", icon="u-shield", line="Половина урона от немагического оружия",
         text="Сопротивление дробящему, колющему и рубящему урону от немагического оружия.", fx=lambda b: {"resist": [f"дробящий, колющий, рубящий (немагический; {b.name})"]}),
    dict(key="spell_resist", kind="epic", name="Дар сопротивления магии", icon="u-magic", line="Преимущество на спасброски от магии",
         text="Преимущество на спасброски от заклинаний и других магических эффектов.", fx=lambda b: {"notes": {"sv:*": MAGIC}}),
    dict(key="fortitude", kind="epic", name="Дар стойкости", icon="u-heart", line="+40 к максимуму хитов", text="Максимум хитов больше на 40.", nums=lambda b: {"hp": 40}),
    dict(key="fate", kind="epic", name="Дар судьбы", icon="u-dice", line="±к10 к чужому броску", uses=(1, "short"),
         text="Видимое существо в 60 футах бросает к20: прибавить к итогу 1к10 или отнять.",
         fx=lambda b: FX(R(b, 1, "short"), *[ACT(b.res + s, "Судьба: " + t, econ="free", effect="none", note="видимое существо в 60 футах", **one(b),
                                                 tmark={"k": "die", "t": "Дар судьбы", "die": "к10", "scope": "any", "uses": 1, "rounds": 1, **({"neg": 1} if s == "_down" else {})})
                                             for s, t in (("_up", "+к10 к броску"), ("_down", "−к10 от броска"))])),
    dict(key="luck", kind="epic", name="Дар удачи", icon="u-clover", line="+к10 к своему броску", uses=(1, "short"),
         text="Прибавить 1к10 к своей проверке, атаке или спасброску.", fx=lambda b: FX(R(b, 1, "short"), {"own_die": [{"key": b.res, "name": b.name, "die": "к10", "res": b.res}]})),
    dict(key="mastery", kind="epic", name="Дар усвоенного заклинания", icon="u-book", line="Заклинание 1 круга без ячейки сколько угодно",
         text="Выберите заклинание 1 круга чародея, колдуна или волшебника: накладывайте его 1 кругом без ячейки.", pick={"k": "mastery", "t": "Заклинание"},
         fx=lambda b: spell(b.pick["en"], "free") if b.pick.get("en") else {}),
    dict(key="asi", kind="epic", many=True, name="Улучшение характеристик", icon="u-levelup", line="+2 к одной или +1 к двум, до 30",
         text="Вместо эпического дара: +2 к одной характеристике или +1 к двум, но не выше 30.", pick={"k": "asi", "t": "Характеристики"},
         nums=lambda b: {"ab": {a: (2 if len(b.pick.get("ab") or []) == 1 else 1, 30) for a in b.pick.get("ab") or []}}),
    dict(key="feat", kind="epic", many=True, name="Новая черта", icon="u-feature", line="Черта на выбор", text="Вместо эпического дара: новая черта, которую одобрил Мастер.",
         pick={"k": "feat", "t": "Черта"}, hand="черту с выбором внутри добавляют в редакторе листа", nums=lambda b: {"feat": b.pick.get("feat")}),
]
BY = {x["key"]: x for x in BOOK}

# Части своего дара: k — вид, поля формы [(имя, подпись, вид поля, варианты)]. Вид поля: num (от, до), opt, dts, spell, text.
PARTS = (
    ("ab", "Характеристика", (("ab", "Какая", "opt", AB), ("n", "Прибавка", "num", (1, 10)), ("cap", "Не выше", "num", (20, 30)))),
    ("ac", "Класс доспеха", (("n", "Прибавка", "num", (1, 5)),)),
    ("save", "Спасброски", (("ab", "Какие", "opt", (("*", "Все"),) + AB), ("n", "Прибавка", "num", (1, 10)))),
    ("hp", "Максимум хитов", (("n", "Прибавка", "num", (1, 200)),)),
    ("speed", "Скорость ходьбы", (("n", "Прибавка, фт.", "num", (5, 60)),)),
    ("def", "Защита от урона", (("w", "Что даёт", "opt", (("resist", "Сопротивление"), ("immune", "Иммунитет"))), ("dt", "Вид урона", "opt", DTS))),
    ("sense", "Чувство", (("w", "Какое", "opt", (("dv", "Тёмное зрение"), ("true", "Истинное зрение"), ("blind", "Слепое зрение"))), ("n", "Дальность, фт.", "num", (5, 300)))),
    ("skill", "Навык", (("sk", "Какой", "skill", ()), ("w", "Что даёт", "opt", (("prof", "Владение"), ("add", "Прибавка"), ("adv", "Преимущество"))), ("n", "Прибавка", "num", (1, 10)))),
    ("adv", "Преимущество на спасброски", (("ab", "Какие", "opt", (("*", "От магии"),) + AB),)),
    ("spell", "Заклинание", (("sp", "Какое", "spell", ()), ("n", "Зарядов за раз", "num", (1, 10)))),
    ("die", "Кость к своему броску", (("die", "Кость", "opt", (("к4", "к4"), ("к6", "к6"), ("к8", "к8"), ("к10", "к10"), ("к12", "к12"))),
                                      ("w", "К чему", "opt", (("*", "Любой бросок"), ("atk", "Атака"), ("save", "Спасбросок"), ("check", "Проверка"))))),
    ("heal", "Лечение", (("n", "Хитов", "num", (1, 200)), ("econ", "Чем", "opt", (("action", "Действие"), ("bonus", "Бонусное действие"))))),
    ("hit", "Урон при попадании", (("dice", "Кости", "opt", tuple((x, x) for x in ("1к4", "1к6", "1к8", "1к10", "1к12", "2к6", "2к8"))), ("dt", "Вид урона", "opt", DTS))),
)
PART = {p[0]: p for p in PARTS}
SPENDS = {"spell", "die", "heal"}          # части, которые тратят применения
