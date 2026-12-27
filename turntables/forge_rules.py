"""Кирпичи своих умений (turntables/class_forge.py): из чего Мастер собирает механику класса и подкласса.

BLOCKS описывает каждый кирпич один раз: по этому описанию форму рисует static/class-forge.js, clean() проверяет присланное,
а make() переводит кирпич в те же описания, на которых работают книжные подклассы (subclasses_data: HIT, REACT, ACT, STANCE,
TRIG; эффекты листа — class_options.merge_fx).

Число (поле num): {"k": "n", "plus": 3} — просто 3; k — ещё prof, half_prof, характеристика, lvl, half_lvl, third_lvl, lvl5
(уровень × 5), к нему прибавляется plus. И число, и кости могут расти: {"by": [[1, …], [5, …]]} — с какого уровня сколько,
{"col": "Кость тени"} — из столбца таблицы уровней.
"""
import re

from turntables import bestiary
from turntables import class_numbers as CN
from turntables import class_options as CO
from turntables import combat_rules as CR
from turntables import dnd_data as D
from turntables import feat_edit as FE
from turntables import feats_data as FD
from turntables import inventory as I
from turntables import subclasses_data as SD

AB = [(a["id"], a["name"]) for a in D.ABILITIES]
SHORT = FE.SHORT
DTYPES = [(k, ru) for k, ru in CR.DTYPE_RU.items()]
DT_WORD = [("weapon", "Как у оружия")] + [(x, x[:1].upper() + x[1:]) for x in I.DAMAGE_TYPES]
CONDS = [{"id": c["id"], "name": c["name"]} for c in D.CONDITIONS if c["id"] in FE._conds()]
CONDS_ID = {c["id"] for c in CONDS}
NUM_KINDS = [("n", "Число"), ("prof", "Бонус мастерства"), ("half_prof", "Половина бонуса мастерства")] + [(k, f"Модификатор {SHORT[k]}") for k, _ in AB] + \
    [("lvl", "Уровень класса"), ("half_lvl", "Половина уровня"), ("third_lvl", "Треть уровня"), ("lvl2", "Уровень × 2"), ("lvl4", "Уровень × 4"), ("lvl5", "Уровень × 5")]
PLUS = [("", "Ничего")] + [x for x in NUM_KINDS if x[0] != "n"]
RESETS = [("short", "Короткий отдых"), ("long", "Долгий отдых")]
ECON = [("", "Определить по тексту"), ("passive", "Само по себе"), ("action", "Действие"), ("bonus", "Бонусное действие"), ("reaction", "Реакция"),
        ("special", "По решению игрока")]
ACT_ECON = [("action", "Действие"), ("bonus", "Бонусное действие"), ("reaction", "Реакция"), ("free", "Без действия")]
SPELL_WAYS = [("always", "Всегда подготовлены")] + FE.WAYS
ROLLS = [("atk", "Атаки героя"), ("all", "Атаки по герою"), ("ab:*", "Все проверки характеристик"), ("sv:*", "Все спасброски")] + \
    [(f"ab:{k}", f"Проверки {SHORT[k]}") for k, _ in AB] + [(f"sv:{k}", f"Спасброски {SHORT[k]}") for k, _ in AB] + \
    [(f"sk:{s['id']}", s["name"]) for s in D.SKILLS]
NOTE_TO = [("atk", "Атаки"), ("sv:*", "Все спасброски"), ("death", "Спасброски от смерти"), ("conc", "Концентрация"), ("init", "Инициатива"),
           ("ab:*", "Все проверки характеристик"), ("sk:*", "Все навыки")] + ROLLS[4:]
NUMS = [("speed", "Скорость, фт."), ("init", "Инициатива"), ("hp_lvl", "Хиты за каждый уровень"), ("darkvision", "Тёмное зрение, фт."),
        ("dv_plus", "Тёмное зрение дальше на, фт."), ("ac_armor", "КД в любом доспехе"), ("ac_heavy", "КД в тяжёлом доспехе"),
        ("ac_light", "КД без тяжёлого доспеха"), ("ac_dual", "КД с двумя оружиями"), ("fly", "Скорость полёта, фт."), ("swim", "Скорость плавания, фт."),
        ("climb", "Скорость лазанья, фт."), ("burrow", "Скорость копания, фт."), ("blindsight", "Слепое зрение, фт."), ("truesight", "Истинное зрение, фт."),
        ("tremor", "Чувство вибрации, фт.")]
MOVE = {"fly": "Полёт", "swim": "Плавание", "climb": "Лазанье", "burrow": "Копание"}
SENSE = {"blindsight": "Слепое зрение", "truesight": "Истинное зрение", "tremor": "Чувство вибрации"}
TRIGS = [("zero", "Хиты упали до 0"), ("slay", "Герой добил врага"), ("init", "Бросок инициативы"), ("turn_start", "Начало своего хода"), ("foe_turn_start", "Враг начинает ход рядом")]
SPELL_TO = [("damage", "К урону"), ("heal", "К лечению"), ("hit", "К броску атаки"), ("dc", "К Сложности спасбросков")]
CRIT_WHEN = [("hand", "Оружием и без оружия"), ("weapon", "Только оружием"), ("melee", "Рукопашным оружием"), ("ranged", "Дальнобойным оружием"),
             ("unarmed", "Безоружным ударом"), ("spell", "Заклинаниями"), ("any", "Любыми")]
PIERCE_WHEN = [("*", "Любой"), ("weapon", "От оружия"), ("melee", "От рукопашного оружия"), ("ranged", "От дальнобойного оружия"), ("unarmed", "От безоружных ударов"),
               ("spell", "От заклинаний"), ("feature", "От умений")]
SPELL_LEVELS = [("max", "Любой доступный круг"), ("0", "Заговоры")] + [(str(i), f"{i} круг") for i in range(1, 10)]


def f(k, t, label, opts=None, when=None, **kw):
    """Поле кирпича: k — ключ, t — вид, label — подпись, when — {поле: [значения]}, при которых поле нужно."""
    d = {"k": k, "t": t, "label": label, **kw}
    if opts is not None:
        d["opts"] = opts
    if when:
        d["when"] = when
    return d


USE = [f("use", "use", "Тратит", hd=1), f("use_n", "int", "Сколько", lo=1, hi=20, d=1, when={"use": "*"})]
SAVE_OPTS = [("", "Без спасброска")] + AB
SLOTS = [("", "Нет")] + [(str(i), f"Да, от {i} круга") for i in range(1, 10)]
NEEDS = [("", "Всегда"), ("crit", "При критическом попадании"), ("rage", "В ярости"), ("round1", "В первом раунде боя")]
REACT_NEEDS = [("", "Всегда"), ("crit", "Попадание критическое"), ("mode", "У броска было преимущество или помеха"), ("rage", "Герой в ярости")]
ON_FOE = [("adv:by", "Атаки героя по ней с преимуществом"), ("adv:all", "Атаки всех по ней с преимуществом"), ("dis:atk", "Её атаки с помехой"), ("dis:sv:*", "Её спасброски с помехой"),
          ("dis:ab:*", "Её проверки с помехой")]
SLOT = f("slot", "one", "Кончился счётчик — потратить ячейку", SLOTS, when={"use": "*"}, more=1)
NAME = f("name", "text", "Своё название", ph="как у умения", more=1)
NOTE = f("note", "text", "Что помнить", more=1)
MARK = [f("mark", "text", "Метка на цели", ph="например, Дурной глаз", more=1), f("mark_rf", "many", "Пока метка действует", ON_FOE, when={"mark": "*"}),
        f("mark_dur", "one", "Метка держится", FE.DUR, d="10", when={"mark": "*"})]
HAND = [x[0] for x in ACT_ECON]
CIRCLE = [f("circle", "bool", "Тратит ячейку заклинания: кости растут с её кругом"), f("low", "int", "Ячейка не ниже круга", lo=1, hi=9, d=1, when={"circle": [True]}),
          f("step", "int", "Костей больше за каждый круг выше", lo=0, hi=10, d=1, when={"circle": [True], "dice": "*"}), f("cap", "int", "Всего костей не больше", lo=0, hi=40, d=0, zero="без предела", when={"circle": [True], "dice": "*"}, more=1)]
NO_CIRCLE = [dict(x, when=dict(x.get("when") or {}, circle=[False])) for x in (*USE, SLOT)]          # платят ячейкой — счётчик не нужен
WHILE = [("", "Всегда"), ("rage", "В ярости")]          # условие, которое сайт знает и вне удара
AURA_ROLLS = [x for x in ROLLS if x[0] not in ("atk", "all")]          # аура (auras.py) меняет проверки и спасброски
WITH = [("rage", "Само, вместе с яростью"), ("wild", "Само, вместе с «Диким обликом»")]          # with_ (subclass_mech.together)
AGAIN = [("", "Не меняется"), ("long", "После долгого отдыха"), ("any", "После любого отдыха")]          # окно «Что дал отдых» (rest_choices.py)
BLOCKS = [
    {"t": "res", "name": "Счётчик", "icon": "u-hourglass", "hint": "Сколько раз можно и когда вернётся: появится в счётчиках героя", "fields": [
        f("name", "text", "Название", ph="как у умения"), f("max", "num", "Сколько раз"), f("reset", "one", "Возвращается", RESETS, d="long")]},
    {"t": "act", "name": "Своё действие", "icon": "u-action", "hint": "Урон, лечение, спасбросок целей, состояние: окно «Действие» подставит всё само", "fields": [
        f("econ", "one", "Чем применяется", ACT_ECON, d="action"),
        f("effect", "one", "Что делает", FE.DOES, d="damage"),
        f("dice", "dice", "Кости", when={"effect": ["damage", "heal", "temp"]}), f("dt", "one", "Вид урона", DT_WORD[1:], when={"effect": ["damage"]}),
        f("plus", "one", "И прибавить", PLUS, when={"effect": ["damage", "heal", "temp"]}, more=1),
        f("save", "one", "Спасбросок целей", SAVE_OPTS, when={"effect": ["damage", "none"]}), f("dc", "dc", "Сложность от", when={"save": "*"}),
        f("half", "bool", "При успехе половина урона", when={"save": "*", "effect": ["damage"]}),
        f("cond", "cond", "Состояние", more=1), f("dur", "one", "На сколько", FE.DUR, when={"cond": "*"}),
        f("again", "one", "Повторный спасбросок", FE.AGAIN, when={"cond": "*", "save": "*"}),
        *CIRCLE, *NO_CIRCLE, f("area", "text", "Цели", ph="например, все в 10 фт.", more=1), *MARK,
        f("cap", "bool", "Лечит не выше половины хитов", when={"effect": ["heal"]}, more=1), f("pool", "num", "На всех не больше", when={"effect": ["heal", "temp"]}, more=1),
        f("table_die", "text", "Таблица исходов: чем бросают", ph="к6", more=1),
        f("table", "rows", "Исходы", of=[f("lo", "int", "От", lo=1, hi=100, d=1), f("hi", "int", "До", lo=1, hi=100, d=1), f("name", "text", "Исход"), f("text", "text", "Что происходит")],
          add="Исход", when={"table_die": "*"}), NAME, NOTE]},
    {"t": "hit", "name": "При попадании", "icon": "u-combat", "hint": "Дополнительный урон или спасбросок цели после удара", "fields": [
        f("when", "one", "Когда", FE.WHEN, d="weapon"), f("per", "one", "Как часто", FE.PER, d="turn"),
        f("dice", "dice", "Урон"), f("dt", "one", "Вид урона", DT_WORD, d="weapon", when={"dice": "*"}), f("plus", "one", "И прибавить", PLUS, when={"dice": "*"}, more=1),
        f("vs", "many", "Только против", [(k, v[0]) for k, v in CR.CREATURES.items()], empty="любой цели", more=1),
        f("need", "need", "При каком условии", NEEDS, more=1), f("sneak", "int", "Отнять кости «Скрытой атаки»", lo=0, hi=10, d=0, zero="0", more=1),
        f("save", "one", "Спасбросок цели", SAVE_OPTS), f("dc", "dc", "Сложность от", when={"save": "*"}), f("cond", "cond", "При провале", when={"save": "*"}),
        f("until", "one", "До каких пор", FE.UNTIL, when={"save": "*", "cond": "*"}), f("fail", "text", "Что ещё при провале", when={"save": "*"}),
        f("gate", "bool", "Урон — только при провале", when={"save": "*", "dice": "*"}), f("title", "text", "Оговорка к спасброску", ph="в темноте цель вычитает 1к6", when={"save": "*"}, more=1),
        *CIRCLE, *NO_CIRCLE[:2], *MARK, NAME]},
    {"t": "react", "name": "Реакция", "icon": "u-shield", "hint": "Окно само спросит, когда по герою или союзнику попали", "fields": [
        f("effect", "one", "Что делает", FE.EFFECTS, d="reduce"),
        f("on", "one", "Когда попали", FE.ON, d="me", when={"effect": [k for k, _ in FE.EFFECTS if k not in ("take", "vanish")]}),
        f("any", "bool", "Отвечает на любой урон, не только на атаку", when={"effect": list(FE.ANY)}),
        f("dts", "many", "Виды урона", DTYPES, when={"effect": ["resist"]}, empty="любой урон"),
        f("dice", "dice", "Кость", when={"effect": ["reduce", "back", "minus"]}), f("plus", "one", "И прибавить", PLUS, when={"effect": ["reduce", "back", "minus"]}),
        f("add", "num", "Прибавка к КД", when={"effect": ["ac"]}), f("dt", "one", "Вид урона", DT_WORD[1:], when={"effect": ["back"]}),
        f("save", "one", "Спасбросок обидчика", AB, d="dex", when={"effect": ["back"]}), f("dc", "dc", "Сложность от", when={"effect": ["back"]}),
        f("half", "bool", "При успехе половина урона", when={"effect": ["back"]}), *USE, f("need", "one", "При каком условии", REACT_NEEDS, more=1), NAME, NOTE]},
    {"t": "stance", "name": "Облик или стойка", "icon": "u-magic", "hint": "Действует какое-то время: метка на герое со сроком", "fields": [
        f("econ", "one", "Чем включается", ACT_ECON + WITH, d="bonus", help={"when": {"econ": ["rage", "wild"]}, "text": "Кончится тоже само. Нужен герой, у которого есть «Ярость» или «Дикий облик»"}),
        f("dur", "one", "Сколько держится", FE.DUR, d="10", when={"econ": HAND}), *USE, dict(SLOT, when={"use": "*", "econ": HAND}),
        f("dur_lvl", "int", "Дольше с уровня", lo=0, hi=20, d=0, zero="нет", more=1, when={"econ": HAND}), f("dur2", "one", "Тогда держится", FE.DUR, d="600", when={"dur_lvl": "*"}),
        f("hurt", "bool", "Кончится, если герой получит урон", more=1, when={"econ": HAND}), f("conc", "bool", "Требует концентрации", more=1, when={"econ": HAND}),
        f("rage", "bool", "Только в ярости", more=1, when={"econ": HAND}), f("once", "bool", "Только на следующую атаку", more=1, when={"econ": HAND}),
        f("adv", "many", "Преимущество", ROLLS, more=1), f("dis", "many", "Помеха", ROLLS, more=1), f("resist", "many", "Сопротивление урону", DTYPES, more=1),
        f("nm", "bool", "Кроме магического оружия", when={"resist": "*"}),
        f("ac", "num", "К КД", more=1), f("temp", "num", "Временные хиты", more=1), f("temp_dice", "dice", "Временные хиты костями", more=1, when={"econ": HAND}), f("atk", "num", "К попаданию оружием", more=1),
        f("crit", "one", "Критическое попадание", [("", "На 20"), ("19", "На 19–20"), ("18", "На 18–20")], more=1), f("spd", "int", "Скорость станет, фт.", lo=0, hi=120, step=5, d=0, zero="прежняя", more=1),
        f("cond", "cond", "Состояние на герое", more=1), f("thorns", "dice", "Урон тому, кто ударил вблизи", more=1), f("thorns_dt", "one", "Вид этого урона", DT_WORD[1:], when={"thorns": "*"}),
        f("opts", "rows", "Варианты облика", of=[f("name", "text", "Вариант"), f("text", "text", "Что помнить")], add="Вариант", more=1, when={"econ": HAND}), NAME, NOTE]},
    {"t": "trig", "name": "Само в нужный миг", "icon": "u-bell", "hint": "Сайт сам сработает в бою: хиты упали до нуля, начался ход, враг добит", "fields": [
        f("on", "one", "Когда", TRIGS, d="zero"),
        f("do", "one", "Что будет", [("one", "Останется 1 хит"), ("awake", "В ярости не потеряет сознание")], d="one", when={"on": ["zero"]}),
        f("heal", "num", "Лечение, пока хитов не больше половины", when={"on": ["turn_start"]}),
        f("ft", "int", "На каком расстоянии, фт.", lo=5, hi=120, step=5, d=10, when={"on": ["foe_turn_start"]}),
        f("dmg", "num", "Урон", when={"on": ["foe_turn_start"]}), f("dt", "one", "Вид урона", DT_WORD[1:], when={"on": ["foe_turn_start"]}),
        f("stance", "stance", "Только пока действует", when={"on": ["foe_turn_start"]}), f("n", "int", "Сколько вернётся, если пусто", lo=0, hi=20, d=1, zero="полностью", when={"on": ["init"]}),
        f("slay_temp", "num", "Временные хиты", when={"on": ["slay"]}), f("slay_heal", "num", "Лечение", when={"on": ["slay"]}),
        f("use", "use", "Счётчик", when={"on": ["zero", "init", "slay"]}), f("back", "int", "Сколько вернуть в счётчик", lo=1, hi=20, d=1, when={"on": ["slay"], "use": "*"}), NAME]},
    {"t": "aura", "name": "Аура", "icon": "u-aoe-sphere", "hint": "Помогает всем своим рядом: героям, НПС отряда, спутникам", "fields": [
        f("ft", "int", "Радиус, фт.", lo=5, hi=120, step=5, d=10), f("who", "one", "На кого", [("all", "На героя и союзников"), ("ally", "Только на союзников")], d="all"),
        f("save", "num", "К спасброскам"), f("save_ab", "many", "К каким спасброскам", AB, empty="ко всем", more=1),
        f("adv", "many", "Преимущество", AURA_ROLLS, more=1), f("resist", "many", "Сопротивление урону", DTYPES + [("spell", "урон заклинаний")], more=1),
        f("conds", "many", "Иммунитет к состояниям", "conds", more=1),
        f("dice", "dice", "К урону оружием", more=1), f("dt", "one", "Вид урона", DT_WORD, d="weapon", when={"dice": "*"}), f("per", "one", "Как часто", FE.PER, d="turn", when={"dice": "*"}),
        f("ac", "num", "К КД", more=1), f("init", "num", "К инициативе", more=1),
        f("speed", "int", "К скорости, фт.: кто начал ход рядом", lo=0, hi=60, step=5, d=0, more=1), f("stance", "stance", "Только пока действует", more=1), NAME]},
    {"t": "strike", "name": "Своя атака", "icon": "u-flame", "hint": "Когти, тень-пуля, луч: появится среди атак героя", "fields": [
        f("name", "text", "Название", need=1), f("reach", "one", "Какая", [("melee", "Рукопашная"), ("ranged", "Дальнобойная")], d="melee"), f("range", "text", "Дистанция", ph="80/240", when={"reach": ["ranged"]}),
        f("ability", "one", "Характеристика", [("", "Как у Сл")] + AB + [("finesse", "Сила или Ловкость")]), f("dice", "dice", "Урон"), f("dt", "one", "Вид урона", DT_WORD[1:]),
        f("save", "one", "Вместо броска — спасбросок цели", [("", "Нет, бросок атаки")] + AB, more=1), f("flat", "bool", "Урон без модификатора", more=1),
        f("use", "use", "Тратит", more=1), NOTE]},
    {"t": "mate", "name": "Спутник", "icon": "u-users", "hint": "Зверь, дух или механизм со своим статблоком: числа растут с героем", "fields": [
        f("name", "text", "Название", need=1), f("kind", "text", "Кто это", ph="Средний зверь"), f("ac", "num", "КД"), f("hp", "num", "Хиты"), f("speed", "text", "Скорость", ph="40 фт."),
        f("ab", "six", "Характеристики"),
        f("acts", "rows", "Действия", of=[f("name", "text", "Название"), f("dice", "dice", "Урон при попадании", free=1), f("dt", "one", "Вид урона", DT_WORD[1:]), f("text", "text", "Что ещё", ph="Сл {Сл}, к урону +{БМ}")], add="Действие"),
        f("traits", "rows", "Особенности", of=[f("name", "text", "Название"), f("text", "text", "Текст")], add="Особенность", more=1),
        f("resist", "many", "Сопротивление урону", DTYPES, more=1), f("immune", "many", "Иммунитет к урону", DTYPES, more=1), f("senses", "text", "Чувства", ph="тёмное зрение 60 фт.", more=1),
        f("note", "text", "Правила спутника", ph="ходит сразу после вас", more=1)]},
    {"t": "beast", "name": "Существо из бестиария", "icon": "u-footprints", "hint": "Спутник с готовым статблоком: волк, грифон, скелет — и чем он сильнее обычного", "fields": [
        f("name", "text", "Название", ph="как у умения"), f("forms", "many", "Кто это: одно существо или несколько на выбор", "beasts"),
        f("many", "num", "Сколько сразу, не больше", more=1), f("hp", "num", "Хитов больше на"), f("ac", "num", "КД больше на"), f("atk", "num", "К попаданию"), f("dmg", "num", "К урону"),
        f("save", "num", "К спасброскам"), f("after", "bool", "Ходит сразу после героя"), f("note", "text", "Правила спутника", ph="служит час, слушает приказы голосом", max=300, more=1)]},
    {"t": "shape", "name": "Новые облики", "icon": "u-shape", "hint": "Кем ещё может стать герой: не только зверем", "fields": [
        f("name", "text", "Название", ph="как у умения"), f("by", "one", "Кто подходит", [("types", "Все такого вида и опасности"), ("ids", "Только выбранные существа")], d="types"),
        f("types", "many", "Виды существ", [(k, v[0]) for k, v in CR.CREATURES.items()], when={"by": ["types"]}), f("cr", "dice", "Опасность не выше", cr=1, ph="1/2", when={"by": ["types"]}),
        f("ids", "many", "Существа", "beasts", when={"by": ["ids"]}),
        f("n", "int", "Применений «Дикого облика»", lo=0, hi=5, d=1, zero="ни одного"), f("use", "use", "И ещё тратит"), USE[1],
        f("mins", "num", "Держится, минут", more=1)]},
    {"t": "spells", "name": "Заклинания", "icon": "u-spell", "hint": "Герой получает их сам, на своих уровнях", "fields": [
        f("way", "one", "Как накладываются", SPELL_WAYS, d="always"),
        f("rows", "rows", "Список", of=[f("lvl", "int", "С уровня", lo=1, hi=20, d=1), f("names", "spells", "Заклинания")], add="Уровень")]},
    {"t": "spellpick", "name": "Заклинания на выбор", "icon": "u-book", "hint": "Игрок выберет сам, сверх обычного числа", "fields": [
        f("name", "text", "Название", ph="как у умения"), f("n", "int", "Сколько", lo=1, hi=10, d=1), f("level", "one", "Круг", SPELL_LEVELS, d="0"),
        f("cls", "many", "Из списков", "casters", empty="любой класс"), f("school", "many", "Школы", "schools", empty="любая школа"),
        f("way", "one", "Как накладываются", [("", "Как заклинания класса")] + FE.WAYS), f("rest", "one", "Когда можно сменить", AGAIN)]},
    {"t": "expanded", "name": "Расширенный список", "icon": "u-scroll", "hint": "Заклинания, которые можно выучить как заклинания класса", "fields": [
        f("rows", "rows", "Список", of=[f("lvl", "int", "Круг", lo=1, hi=9, d=1), f("names", "spells", "Заклинания")], add="Круг")]},
    {"t": "sadd", "name": "Прибавка к заклинаниям", "icon": "u-swirl", "hint": "Урон, лечение, бросок атаки или Сложность: сайт прибавит сам", "fields": [
        f("to", "one", "К чему", SPELL_TO, d="damage"), f("n", "num", "Сколько"), f("dice", "dice", "Кости", when={"to": ["damage", "heal"]}),
        f("dt", "one", "Вид урона", [("", "Как у заклинания")] + DT_WORD[1:], when={"to": ["damage"]}),
        f("per", "int", "И за каждый круг ячейки", lo=0, hi=20, d=0, zero="0", when={"to": ["damage", "heal"]}, more=1),
        f("what", "one", "Каким заклинаниям", [("", "Всем"), ("cantrip", "Заговорам"), ("lv", "За ячейку, от 1 круга")]), f("own", "bool", "Только заклинаниям этого класса"),
        f("how", "one", "С чем заклинание", [("", "С любым"), ("atk", "С броском атаки"), ("save", "Со спасброском")], when={"to": ["damage", "heal"]}, more=1),
        f("dts", "many", "Только с таким уроном", DTYPES, when={"to": ["damage"]}, more=1), f("schools", "many", "Только этих школ", "schools", more=1), f("names", "spells", "Только эти заклинания", more=1),
        f("need", "need", "При каком условии", WHILE, more=1),
        f("opt", "bool", "Решает игрок: отметка в окне «Действие»", when={"to": ["damage", "heal"]}), f("use", "use", "Тратит", hd=1, when={"opt": [True]}), USE[1],
        f("turn", "bool", "Раз в ход", when={"opt": [True]}), NAME]},
    {"t": "prof", "name": "Владения", "icon": "u-feature", "hint": "Навыки, инструменты, оружие, доспехи, языки, спасброски", "fields": [
        f("fixed", "profs", "Даёт сразу"), f("saves", "many", "Спасброски", AB),
        f("skill_n", "int", "Навыков на выбор", lo=0, hi=8, d=0, zero="нет"), f("skills", "many", "Из каких", [(s["id"], s["name"]) for s in D.SKILLS], when={"skill_n": "*"}, empty="любые"),
        f("expert_n", "int", "Компетентность: навыков", lo=0, hi=8, d=0, zero="нет")]},
    {"t": "num", "name": "Число листа", "icon": "u-levelup", "hint": "Скорость, хиты, инициатива, КД, зрение", "fields": [
        f("what", "one", "Что меняется", NUMS, d="speed"),
        f("v", "num", "На сколько", help={"when": {"what": ["hp_lvl"]}, "text": "Умножается на уровень класса. Число выросло — хиты вырастут и за прежние уровни, как от Телосложения."})]},
    {"t": "ac", "name": "КД без доспехов", "icon": "u-shield", "hint": "Своя формула КД", "fields": [
        f("base", "int", "Основа", lo=8, hi=20, d=10), f("abs", "many", "И прибавить модификаторы", AB, d=["dex"]), f("shield", "bool", "Можно со щитом", d=True)]},
    {"t": "def", "name": "Стойкость", "icon": "u-heart", "hint": "Сопротивления и иммунитеты, которые действуют всегда", "fields": [
        f("resist", "many", "Сопротивление урону", DTYPES), f("immune", "many", "Иммунитет к урону", DTYPES), f("conds", "many", "Иммунитет к состояниям", "conds")]},
    {"t": "note", "name": "Подсказка к броскам", "icon": "u-dice", "hint": "Преимущества и оговорки — рядом с нужным броском", "fields": [
        f("rows", "rows", "Подсказки", of=[f("to", "one", "К чему", NOTE_TO, d="sv:*"), f("text", "text", "Что написать", ph="яд: преимущество")], add="Подсказку")]},
    {"t": "atk", "name": "Атаки", "icon": "u-dash", "hint": "Дополнительная атака, критическое попадание", "fields": [
        f("n", "one", "Атак за действие", [("", "Как было"), ("2", "Две"), ("3", "Три"), ("4", "Четыре")]),
        f("crit", "one", "Критическое попадание", [("", "На 20"), ("19", "На 19–20"), ("18", "На 18–20")]),
        f("crit_when", "one", "Какими атаками", CRIT_WHEN, d="hand", when={"crit": "*"}), f("crit_need", "need", "При каком условии", WHILE, when={"crit": "*"}),
        f("crit_vs", "many", "Только против", [(k, v[0]) for k, v in CR.CREATURES.items()], empty="любой цели", when={"crit": "*"}, more=1),
        f("magic", "bool", "Удары считаются магическими"), f("ability", "one", "Атаковать можно и от", [("", "Как обычно")] + AB)]},
    {"t": "pierce", "name": "Урон сквозь защиту", "icon": "u-wall", "hint": "Сопротивление или иммунитет цели этому урону не помеха", "fields": [
        f("when", "one", "Какой урон", PIERCE_WHEN, d="*"), f("dts", "many", "Только такого вида", DTYPES, empty="любого"), f("imm", "bool", "И сквозь иммунитет"),
        f("need", "need", "При каком условии", WHILE)]},
    {"t": "pick", "name": "Выбор игрока", "icon": "u-users", "hint": "Свои варианты: у каждого — свой текст и своя механика", "fields": [
        f("name", "text", "Название выбора", ph="как у умения"), f("n", "count", "Сколько выбирает"), f("rest", "one", "Когда можно сменить", AGAIN),
        f("items", "items", "Варианты")]},
    {"t": "bookpick", "name": "Выбор из книги", "icon": "u-book", "hint": "Боевой стиль, приёмы, метамагия, воззвания", "fields": [
        f("set", "one", "Что выбирает", "sets"), f("n", "count", "Сколько")]},
    {"t": "grow", "name": "Растёт с уровнем", "icon": "u-levelup", "hint": "Строка таблицы уровней: её видно в листе и при повышении", "fields": [
        f("name", "text", "Название", need=1), f("v", "dice", "Значение", text=1)]},
]
BY_TYPE = {b["t"]: b for b in BLOCKS}
IN_ITEM = [b["t"] for b in BLOCKS if b["t"] not in ("pick", "bookpick", "grow", "res", "spellpick", "mate", "beast")]      # что бывает у варианта выбора
BOOK_SETS = ("fstyle", "maneuver", "metamagic", "invocation", "pact", "discipline", "arcane_shot", "rune", "infusion", "favored_enemy", "favored_terrain",
             "hunter_prey", "hunter_defense", "totem_spirit", "totem_aspect")


def option_lists():
    """Списки, которые собираются на ходу: классы с заклинаниями, школы, состояния, книжные наборы вариантов, счётчики книг."""
    return {"casters": [(c["id"], c["name"]) for c in FE.caster_classes() if not c.get("off")], "schools": [(s, s) for s in FE._schools()],
            "conds": [(c["id"], c["name"]) for c in CONDS], "beasts": beasts(), "sets": [(k, CO.OPTIONS[k]["name"]) for k in BOOK_SETS if k in CO.OPTIONS], "book_res": book_res()}


_BEASTS = []


def beasts():
    """Существа справочника для «Существа из бестиария» и «Новых обликов»: [(id, «Волк, опасность 1/4»)]."""
    if not _BEASTS:
        _BEASTS.extend(sorted(((m["id"], f"{m['name']}, опасность {m.get('cr') or '—'}") for m in bestiary.SRD if not m.get("summon")), key=lambda x: x[1]))
    return list(_BEASTS)


_BOOK_RES = []


def book_res():
    """Счётчики книжных классов и подклассов: [(ключ, название, чей)] — своё умение может тратить ци или единицы чародейства."""
    if not _BOOK_RES:
        seen = set()
        for c in D.CLASSES:
            if c.get("own"):
                continue
            base = {"class": c["id"], "level": 20, "abilities_base": {a: 14 for a, _ in AB}}
            for sub in [None] + [s for s in c["subclasses"] if not s.get("own")]:
                calc = D.compute(dict(base, subclass=sub["id"] if sub else ""))
                for key, name, *_ in D.class_resources(calc) + [r for r in calc["fx"].get("res") or []]:
                    if key not in seen:
                        seen.add(key)
                        _BOOK_RES.append((key, name, c["name"] + (f", {sub['name']}" if sub else "")))
    return list(_BOOK_RES)


# --------------------------------------------------------------------------------------------------------------
# Проверка присланного
# --------------------------------------------------------------------------------------------------------------
CR_TEXT = re.compile(r"1/[248]|\d{1,2}")
DICE = re.compile(r"\d{1,2}к\d{1,3}([+-]\d{1,3})?|\d{1,3}")


def line(v, lim=100):
    return " ".join(str(v if isinstance(v, (str, int, float)) else "").split())[:lim]


def para(v, lim=6000):
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+", " ", str(v if isinstance(v, str) else "")).replace("\r", "")).strip()[:lim]


def num(v, lo, hi, d=0):
    try:
        return max(lo, min(hi, int(str(v).replace("−", "-").replace("+", "").strip())))
    except (TypeError, ValueError):
        return d


def dice(v):
    return CN.tidy(v)


def _by(v, one):
    """Рост: {"by": [[уровень, значение]]} по возрастанию уровней или {"col": столбец}; None — не рост."""
    if not isinstance(v, dict):
        return None
    if v.get("col"):
        return {"col": line(v["col"], 50)}
    if isinstance(v.get("by"), list):
        rows = {num(r[0], 1, 20, 1): one(r[1]) for r in v["by"][:20] if isinstance(r, list) and len(r) == 2 and r[1] not in (None, "")}
        return {"by": [[lv, rows[lv]] for lv in sorted(rows)]}
    return None


def clean_num(v):
    grow = _by(v, lambda x: num(x, -99, 999, 0))
    if grow:
        return grow
    if isinstance(v, dict):
        k = v.get("k") if v.get("k") in dict(NUM_KINDS) else "n"
        return {"k": k, "plus": num(v.get("plus"), -99, 999, 0)}
    return {"k": "n", "plus": num(v, -99, 999, 0)} if v not in (None, "") else {"k": "n", "plus": 0}


def empty_num(v):
    return not v or v.get("k") == "n" and not v.get("plus") or v.get("by") == []


def blank(fd, fresh=False):
    """Значение поля, которого у кирпича нет: скрыто условием — или (fresh) появилось позже, чем запись сохранили, и тогда
    оно такое же, как у только что добавленного кирпича (clean_fields без значения из формы)."""
    t, d = fd["t"], fd.get("d")
    if fresh and t in ("bool", "many", "one", "six", "count", "int"):
        ids = [str(o[0]) for o in fd["opts"]] if isinstance(fd.get("opts"), list) else []
        return bool(d) if t == "bool" else [x for x in ids if x in (d or [])] if t == "many" else d or (ids[0] if ids else "") if t == "one" else [10] * 6 if t == "six" else \
            1 if t == "count" else d or 0
    return [] if t in ("many", "rows", "items", "profs", "spells", "six") else fd.get("d", "") if t in ("one", "int") else {"k": "n", "plus": 0} if t == "num" else False if t == "bool" else ""


def _fill(r):
    """Кирпичу — поля, которых не было, когда запись сохраняли: сборка читает их напрямую (r["circle"], r["crit_when"])."""
    spec = BY_TYPE.get(r.get("t")) if isinstance(r, dict) else None
    for fd in spec["fields"] if spec else []:
        if fd["k"] not in r:
            r[fd["k"]] = blank(fd, shown(fd, r))
        if fd["t"] == "rows":
            for row in r[fd["k"]] if isinstance(r[fd["k"]], list) else []:
                for sub in fd["of"] if isinstance(row, dict) else []:
                    if sub["k"] not in row:
                        row[sub["k"]] = blank(sub, shown(sub, row))
        elif fd["t"] == "items":
            for it in r[fd["k"]] if isinstance(r[fd["k"]], list) else []:
                for one in (it.get("blocks") or []) if isinstance(it, dict) else []:
                    _fill(one)


def upgrade(v):
    """Записи прежних версий формы (на месте): «Можно менять после долгого отдыха» было галочкой; полей, которые
    появились у кирпичей позже, в записи нет — они получают пустые значения, как у только что добавленного кирпича."""
    for ft in v.get("feats") or [] if isinstance(v, dict) else []:
        for r in ft.get("blocks") or [] if isinstance(ft, dict) else []:
            if isinstance(r, dict) and isinstance(r.get("rest"), bool):
                r["rest"] = "long" if r["rest"] else ""
            _fill(r)
    return v


def clean_block(raw, ctx, err, item=False):
    """Кирпич из формы → кирпич для хранения; err(текст) — что исправить. ctx — {"cols", "res", "stances", "lists"}."""
    spec = BY_TYPE.get((raw or {}).get("t")) if isinstance(raw, dict) else None
    if not spec or item and spec["t"] not in IN_ITEM:
        return None
    return {"t": spec["t"], "id": raw["id"], **clean_fields(spec["fields"], raw, ctx, err, spec["name"])}


def shown(fd, row):
    """Нужно ли поле при таких значениях остальных (when)."""
    for k, vals in (fd.get("when") or {}).items():
        v = row.get(k)
        if not (v if vals == "*" else v in vals):
            return False
    return True


def clean_fields(fields, raw, ctx, err, what, whole=True):
    out, lists = {}, ctx["lists"]
    for fd in fields:
        k, t, v = fd["k"], fd["t"], raw.get(fd["k"])
        opts = lists[fd["opts"]] if isinstance(fd.get("opts"), str) else fd.get("opts") or []
        ids = [str(o[0]) for o in opts]
        if not shown(fd, out):
            out[k] = blank(fd)
            continue
        if t == "text":
            out[k] = line(v, fd.get("max", 120))
            if fd.get("need") and not out[k]:
                err(f"{what}: впишите название")
        elif t == "bool":
            out[k] = bool(fd.get("d") if v is None else v)
        elif t == "int":
            out[k] = num(v, fd["lo"], fd["hi"], fd.get("d", 0))
        elif t == "six":
            out[k] = [num(x, 1, 30, 10) for x in (list(v) if isinstance(v, list) else [])[:6]]
            out[k] += [10] * (6 - len(out[k]))
        elif t == "need":
            out[k] = v if v in ids or v in ctx["stances"] else ""
        elif t == "one":
            out[k] = str(v) if str(v) in ids else fd.get("d") or (ids[0] if ids else "")
        elif t == "many":
            src = fd.get("d", []) if v is None else v
            out[k] = [x for x in ids if x in [str(y) for y in (src if isinstance(src, list) else [])]]
        elif t == "cond":
            out[k] = v if v in dict(lists["conds"]) else ""
        elif t == "dc":
            out[k] = v if v in SHORT else ""
        elif t == "num":
            out[k] = clean_num(v)
            _known_col(out[k], ctx, err, what)
        elif t == "count":
            grow = _by(v, lambda x: num(x, 0, 30, 0))
            out[k] = grow if grow and "by" in grow and grow["by"] else num(v if not isinstance(v, dict) else 1, 1, 30, 1)
        elif t == "dice":
            one = (lambda x: line(x, 50)) if fd.get("text") else dice
            grow = _by(v, one)
            out[k] = grow if grow else one(v)
            _known_col(out[k], ctx, err, what)
            for x in [r[1] for r in grow.get("by", [])] if grow else [out[k]] if out[k] else []:
                if fd.get("cr"):
                    if not CR_TEXT.fullmatch(x):
                        err(f"{what}: «{x}» не похоже на опасность, нужно вроде 1/2 или 3")
                elif not fd.get("text") and not DICE.fullmatch(x):
                    err(f"{what}: «{x}» не похоже на кости, нужно вроде 2к6 или 5")
        elif t == "use":
            out[k] = v if v in ctx["res"] or v == "hd" and fd.get("hd") or v in {r[0] for r in lists["book_res"]} else ""
            if v and not out[k]:
                err(f"{what}: счётчик, который тратит умение, удалён — выберите другой")
        elif t == "stance":
            out[k] = v if v in ctx["stances"] else ""
        elif t == "spells":
            out[k] = clean_spells(v, err, what)
        elif t == "profs":
            from turntables import proficiencies as P
            known = P.index()
            out[k] = [x for x in dict.fromkeys(v if isinstance(v, list) else []) if isinstance(x, str) and x in known][:40]
        elif t == "rows":
            rows = [clean_fields(fd["of"], r, ctx, err, what, False) for r in (v if isinstance(v, list) else [])[:30] if isinstance(r, dict)]
            out[k] = [r for r in rows if any(r[x["k"]] for x in fd["of"] if x["t"] in ("spells", "text"))]
            if not out[k] and not fd.get("more"):
                err(f"{what}: список пуст")
        elif t == "items":
            out[k] = clean_items(v, ctx, err, what)
    check = whole and CHECK.get(what)          # строка списка внутри кирпича сама не проверяется
    if check:
        check(out, err)
    return out


def _known_col(v, ctx, err, what):
    if isinstance(v, dict) and v.get("col") and v["col"] not in ctx["cols"]:
        err(f"{what}: в таблице уровней нет столбца «{v['col']}»")


def clean_spells(v, err, what):
    from turntables import homebrew as HB
    out = []
    for name in (v if isinstance(v, list) else re.split(r"[,;\n]", v) if isinstance(v, str) else [])[:60]:
        name = line(name, 120)
        en = name and HB._spell_en(name)
        if en:
            ru = HB._spell_ru(en)
            if ru not in out:
                out.append(ru)
        elif name:
            err(f"{what}: нет заклинания «{name}»")
    return out


def clean_items(v, ctx, err, what):
    out, taken = [], set()
    for raw in (v if isinstance(v, list) else [])[:60]:
        if not isinstance(raw, dict) or not (line(raw.get("name")) or para(raw.get("desc"))):
            continue
        name = line(raw.get("name"))
        if not name:
            err(f"{what}: у варианта нет названия")
        one = {"id": ident(raw.get("id"), taken, "v"), "name": name, "desc": para(raw.get("desc")), "lvl": num(raw.get("lvl"), 1, 20, 1), "blocks": []}
        keys = set()
        for b in (raw.get("blocks") if isinstance(raw.get("blocks"), list) else [])[:12]:
            if isinstance(b, dict):
                got = clean_block(dict(b, id=ident(b.get("id"), keys, "b")), ctx, lambda t, n=name: err(f"вариант «{n}», {t[:1].lower() + t[1:]}"), True)
                one["blocks"] += [got] if got else []
        out.append(one)
    if not out:
        err(f"{what}: добавьте хотя бы один вариант")
    return out


def ident(v, taken, prefix):
    """Постоянный ключ строки: на нём держатся счётчики и выборы героев. Правка умения его не меняет."""
    if not (isinstance(v, str) and re.fullmatch(prefix + r"\d{1,4}", v) and v not in taken):
        n = 1
        while f"{prefix}{n}" in taken:
            n += 1
        v = f"{prefix}{n}"
    taken.add(v)
    return v


def _slot_dice_ok(r, err, what):
    """Кости за ячейку растут поштучно, поэтому нужна именно кость: «2к6», а не «5»."""
    vals = [x[1] for x in r["dice"].get("by") or []] if isinstance(r["dice"], dict) else [r["dice"]] if r["dice"] else []
    if r["circle"] and any("к" not in str(x) for x in vals):
        err(f"{what}: за ячейку нужны кости, вроде 2к6")


CHECK = {
    "Своё действие": lambda r, err: (r["effect"] != "none" and not r["dice"] and err("Своё действие: впишите кости или число"),
                                     r["effect"] == "none" and not (r["cond"] or r["note"] or r["area"] or r["use"] or r["circle"] or r["mark"] or r["table"]) and err("Своё действие: укажите состояние, цели или пояснение"),
                                     _slot_dice_ok(r, err, "Своё действие")),
    "При попадании": lambda r, err: (not r["dice"] and not r["save"] and not r["mark"] and err("При попадании: впишите урон, спасбросок цели или метку"),
                                     r["save"] and not (r["cond"] or r["fail"] or r["gate"] or r["mark"]) and err("При попадании: укажите, что будет при провале спасброска"),
                                     r["circle"] and not r["dice"] and err("При попадании: впишите урон за ячейку"), _slot_dice_ok(r, err, "При попадании")),
    "Существо из бестиария": lambda r, err: not r["forms"] and err("Существо из бестиария: выберите, кто это"),
    "Новые облики": lambda r, err: (r["by"] == "types" and not (r["types"] and r["cr"]) and err("Новые облики: выберите виды существ и впишите опасность"),
                                    r["by"] == "ids" and not r["ids"] and err("Новые облики: выберите хотя бы одно существо")),
    "Прибавка к заклинаниям": lambda r, err: empty_num(r["n"]) and not r["dice"] and not r["per"] and err("Прибавка к заклинаниям: укажите, сколько прибавить"),
    "Реакция": lambda r, err: r["effect"] in ("reduce", "back", "minus") and not r["dice"] and err("Реакция: впишите кость"),
    "Своя атака": lambda r, err: not r["dice"] and err("Своя атака: впишите урон"),
    "Спутник": lambda r, err: (empty_num(r["ac"]) or empty_num(r["hp"])) and err("Спутник: впишите КД и хиты"),
    "Аура": lambda r, err: (not (r["adv"] or r["resist"] or r["dice"] or r["conds"] or r["speed"]) and all(empty_num(r[k]) for k in ("save", "ac", "init"))
                            and err("Аура: укажите, что она даёт — спасброски, КД, урон, скорость, сопротивление, иммунитет или преимущество")),
    "Счётчик": lambda r, err: empty_num(r["max"]) and err("Счётчик: укажите, сколько раз"),
    "Само в нужный миг": lambda r, err: (r["on"] == "slay" and empty_num(r["slay_temp"]) and empty_num(r["slay_heal"]) and not r["use"] and err("Само в нужный миг: укажите, что герой получит за добитого врага"),
                                         r["on"] in ("init",) and not r["use"] and err("Само в нужный миг: выберите счётчик, который вернётся"),
                                         r["on"] == "turn_start" and empty_num(r["heal"]) and err("Само в нужный миг: укажите лечение"),
                                         r["on"] == "foe_turn_start" and empty_num(r["dmg"]) and err("Само в нужный миг: укажите урон")),
    "Число листа": lambda r, err: empty_num(r["v"]) and err("Число листа: укажите, на сколько"),
    "Растёт с уровнем": lambda r, err: not r["v"] and err("Растёт с уровнем: впишите значения"),
    "Владения": lambda r, err: not (r["fixed"] or r["saves"] or r["skill_n"] or r["expert_n"]) and err("Владения: выберите хотя бы одно"),
    "Стойкость": lambda r, err: not (r["resist"] or r["immune"] or r["conds"]) and err("Стойкость: выберите хотя бы одно"),
    "Выбор из книги": lambda r, err: not r["set"] and err("Выбор из книги: выберите, что именно"),
}


class PerLevel:
    """«Хиты за каждый уровень» формулой. Сервер считает её вызовом, как любое число умения, а конструктор — в браузере: ему
    нужна сама запись, web — {"k": характеристика или мастерство, "plus": число} или {"by": [20 чисел по уровням]}.
    Прибавка от характеристики не бывает меньше 0: умение хитов не отнимает."""

    def __init__(self, v, cols):
        self.get = number(v, cols, None if v.get("k") == "n" else 0)
        self.web = {"k": v["k"], "plus": v["plus"]} if "k" in v else {"by": [self.get(CO.context(n, {})) for n in range(1, 21)]}

    def __call__(self, c):
        return self.get(c)


# --------------------------------------------------------------------------------------------------------------
# Кирпич → описание для листа и боя
# --------------------------------------------------------------------------------------------------------------
at_level, base_num, rolled = CN.at_level, CN.base_num, CN.rolled


def number(v, cols, lo=None):
    """Число поля num → c → int."""
    return lambda c: CN.count(v, c, cols, lo)


def _look(blocks):
    """Рисунок варианта в окне «Что дал отдых»: вид урона, если он один, иначе знак первой части механики."""
    kinds = {d for r in blocks for d in [*(set(r.get("resist") or []) - {"spell"}), *(r.get("immune") or []), r.get("dt") if r.get("dt") in dict(DTYPES) else ""] if d}
    return {**({"art": kinds.pop()} if len(kinds) == 1 else {}), **({"icon": BY_TYPE[blocks[0]["t"]]["icon"]} if blocks else {})}


class Maker:
    """Собирает описания одного класса или подкласса: rid — короткий ключ записи (c3, s7), dc — характеристика Сл по умолчанию."""

    def __init__(self, rid, cols, dc, level=1):
        self.rid, self.cols, self.dc, self.sets, self.grow, self.attacks, self.names = rid, cols, dc or "con", {}, [], [], {}
        self.die = None          # Кость Хитов класса (class_forge._rows)

    def key(self, fid, bid):
        return f"{self.rid}_{fid}_{bid}"

    def use(self, r):
        """Что тратит кирпич: {"res": ключ, "n": сколько, "res_name": название}."""
        u = r.get("use")
        if not u:
            return {}
        if u == "hd":          # своя кость класса — первой: у мультикласса их несколько видов (app.spend_resource)
            return {"res": f"hd{self.die or ''}", "res_name": "Кость Хитов", **({"n": r["use_n"]} if r.get("use_n", 1) != 1 else {})}
        key = self.key(*u.split(".")) if "." in u else u
        name = self.names.get(u) or next((x[1] for x in book_res() if x[0] == u), "счётчик")
        return {"res": key, "res_name": name, **({"n": r["use_n"]} if r.get("use_n", 1) != 1 else {})}

    def slot_of(self, r):
        return {"slot": int(r["slot"])} if r.get("use") and r.get("slot") else {}

    def circle_of(self, r):
        """Кости по кругу потраченной ячейки: by_slot = {кость, сколько за младший круг, сколько ещё за круг выше, предел, младший круг, прибавка}."""
        roll = rolled(r["dice"], r.get("plus") or "", self.cols) if r["dice"] else lambda c: ""
        part = lambda c: re.match(r"(\d*)(к\d+)?([+-]\d+)?", roll(c) or "0").groups()      # noqa: E731
        return {"by_slot": {"die": lambda c: part(c)[1] or "", "first": lambda c: int(part(c)[0] or 0), "step": r["step"] if r["dice"] else 0, "cap": r["cap"] or 0, "low": r["low"] or 1,
                            "plus": lambda c: int(part(c)[2] or 0)}}

    def need_of(self, r, k="need"):
        """Условие: «в ярости» или пока действует свой облик."""
        return {"need": f"mark:{self.key(*r[k].split('.'))}" if "." in r[k] else r[k]} if r[k] else {}

    def mark_of(self, r, hit=False):
        """Метка на цели: {"t", "rf", "rounds" или "until"} — как у меток книжных умений."""
        d = r["mark_dur"]
        when = ({"until": d} if hit else {"rounds": 1}) if d in ("start", "end") else dict({"rounds": int(d)} if d else {}, **({"until": ""} if hit else {}))
        return {"t": r["mark"], **({"rf": " ".join(r["mark_rf"])} if r["mark_rf"] else {}), **when}

    def dc_of(self, r):
        return FD.dc(r.get("dc") or self.dc)

    def feature(self, ft):
        """Мета умения: {"picks", "fx", "kind", "n"} из всех его кирпичей."""
        meta, parts = {}, []
        for r in ft["blocks"]:
            fx = getattr(self, "_" + r["t"].replace("def", "defence"))(ft, r, meta)
            if fx:
                parts.append(fx)
        if ft.get("econ"):
            meta["econ"] = ft["econ"]
        if parts:
            meta["fx"] = FD.join(*parts) if len(parts) > 1 else parts[0]
        return meta

    def _res(self, ft, r, meta):
        name = r["name"] or ft["name"]
        return {"res": [(self.key(ft["id"], r["id"]), name, number(r["max"], self.cols, 1), r["reset"])]}

    def _act(self, ft, r, meta):
        kw = {k: r[k] for k in ("econ", "effect", "dt", "save", "half", "cond", "area", "note") if r[k]}
        if r["circle"]:
            kw.update(self.circle_of(r))
        elif r["dice"]:
            kw["dice"] = rolled(r["dice"], r["plus"], self.cols)
        if r["save"]:
            kw["dc"] = self.dc_of(r)
        if r["cond"] and r["dur"]:
            kw.update({"until": r["dur"]} if r["dur"] in ("start", "end") else {"rounds": int(r["dur"])})
        if r["again"] and r["cond"] and r["dur"] in FE.LONG:
            kw["resave"] = r["again"]
        if r["mark"]:
            kw["tmark"] = self.mark_of(r)
        if r["cap"]:
            kw["cap"] = "half"
        if not empty_num(r["pool"]):
            kw["pool"] = number(r["pool"], self.cols, 1)
        if r["table"]:
            kw.update(table=[((x["lo"], max(x["lo"], x["hi"])), x["name"], x["text"]) for x in r["table"]], table_die=r["table_die"])
        kw.update(self.slot_of(r))
        return SD.ACT(self.key(ft["id"], r["id"]), r["name"] or ft["name"], feat=ft["name"], **kw, **self.use(r))

    def _hit(self, ft, r, meta):
        name, d = r["name"] or ft["name"], rolled(r["dice"], r["plus"], self.cols) if r["dice"] else ""
        per = "раз в ход" if r["per"] == "turn" else "при каждом попадании"
        kw = self.circle_of(r) if r["circle"] else self.use(r)
        if r["vs"]:
            kw["vs"] = tuple(r["vs"])
        if r["need"]:
            own = "." in r["need"]
            kw["need"] = f"mark:{self.key(*r['need'].split('.'))}" if own else r["need"]
            kw["need_why"] = f"нужно, чтобы действовало «{self.names.get(r['need'], 'умение')}»" if own else {"rage": "только в ярости", "round1": "только в первом раунде"}.get(r["need"], "")
        if r["sneak"]:
            kw["sneak"] = r["sneak"]
            per = f"−{r['sneak']}к6 «Скрытой атаки»"
        if r["save"]:
            kw["save"] = FD.SAVE(r["save"], self.dc_of(r), cond=r["cond"], until=r["until"], fail=r["fail"], gate=int(r["gate"]))
            if r["title"]:
                kw["save"]["title"] = f"{name} ({r['title']})"
        if r["mark"]:
            (kw["save"] if r["save"] else kw)["tmark"] = self.mark_of(r, True)
        fx = SD.HIT(self.key(ft["id"], r["id"]), name, d, dt=r["dt"], when=r["when"], per=r["per"], cost=per, **kw)
        if r["circle"]:
            per += ", за ячейку"
        if d and r["when"] in ("weapon", "any", "melee", "ranged"):
            word = CR.DTYPE_IN.get(CR.dtype_id(r["dt"]) or "", "") if r["dt"] != "weapon" else ""
            foes = f" {CR.against(r['vs'])}" if r["vs"] else ""
            fx["atk"] = {"extra": [(r["when"], lambda c: f"{'при критическом попадании' if r['need'] == 'crit' else per} +{d(c)}" + (f" {word}" if word else "") + foes + f" ({name})")]}
        return fx

    def _react(self, ft, r, meta):
        e = r["effect"]
        kw = {"effect": "half" if e == "resist" else e, "on": {"take": "ally", "vanish": "me"}.get(e) or r["on"], **self.use(r)}
        if r["note"]:
            kw["note"] = r["note"]
        if e == "resist":
            kw["dts"] = "+".join(k for k, _ in DTYPES if not r["dts"] or k in r["dts"])
        if r["any"]:
            kw["any"] = 1
        if e in ("reduce", "minus"):
            kw["die"] = rolled(r["dice"], r["plus"], self.cols)
        if e == "ac":
            kw["add"] = number(r["add"], self.cols, 1)
        if r["need"]:
            kw["need"] = r["need"]
        if e == "uncrit":
            kw["need"] = "crit"
        if e == "vanish":
            kw["till"] = "end"
        if e == "back":
            from turntables import homebrew as HB
            kw.update(dice=rolled(r["dice"], r["plus"], self.cols), dt=HB._DT_IN[r["dt"]][0], save=r["save"], half=r["half"], dc=self.dc_of(r))
        return SD.REACT(self.key(ft["id"], r["id"]), r["name"] or ft["name"], **kw)

    def _stance(self, ft, r, meta):
        tied = r["econ"] in ("rage", "wild")          # включается и кончается сам, сроков и нажатий нет
        kw = {"with_": r["econ"]} if tied else {"econ": r["econ"]}
        kw.update(feat=ft["name"], **self.use(r))
        if tied:
            pass
        elif r["dur_lvl"]:            # с этого уровня держится дольше: до начала или конца хода — срок другого вида, поэтому оба ключа считаются по уровню
            now = lambda c: r["dur2"] if c.lvl >= r["dur_lvl"] else r["dur"]      # noqa: E731
            kw.update(until=lambda c: now(c) if now(c) in ("start", "end") else None, rounds=lambda c: int(now(c)) if now(c) not in ("", "start", "end") else None)
        else:
            kw.update({"until": r["dur"]} if r["dur"] in ("start", "end") else {"rounds": int(r["dur"]) if r["dur"] else None})
        rf = " ".join([f"adv:{x}" for x in r["adv"]] + [f"dis:{x}" for x in r["dis"]])
        if rf:
            kw["rf"] = rf
        if r["resist"]:
            kw.update(resist="+".join(r["resist"]), **({"nm": 1} if r["nm"] else {}))
        for k in ("ac", "temp", "atk"):
            if not empty_num(r[k]):
                kw[k] = number(r[k], self.cols, 0)
        for k in ("spd", "cond", "note", "conc"):
            if r[k]:
                kw[k] = r[k]
        if r["crit"]:
            kw["crit"] = int(r["crit"])
        if r["cond"]:
            kw["hold"] = 1              # состояние держится, пока действует облик
        if r["hurt"]:
            kw["end"] = "hurt"
        if r["rage"]:
            kw["need"] = "rage"
        if r["once"]:
            kw["once"] = 1
        if r["temp_dice"]:
            kw["temp_dice"] = rolled(r["temp_dice"], "", self.cols)
        if r["thorns"]:
            kw["thorns"] = {"dice": rolled(r["thorns"], "", self.cols), "dt": CR.dtype_id(r["thorns_dt"]) or "", "ft": 5}
        if r["opts"]:
            kw["opts"] = [(f"o{i + 1}", x["name"], x["text"]) for i, x in enumerate(r["opts"])]
        kw.update(self.slot_of(r))
        return SD.STANCE(self.key(ft["id"], r["id"]), r["name"] or ft["name"], **kw)

    def _trig(self, ft, r, meta):
        on, u = r["on"], self.use(r)
        kw = {"slay": lambda: {**{k: number(r["slay_" + k], self.cols, 0) for k in ("heal", "temp") if not empty_num(r["slay_" + k])}, **u, "n": r["back"] if u else 0},
              "zero": lambda: {"do": r["do"], **u}, "init": lambda: {**u, **({"n": r["n"]} if r["n"] else {})}, "turn_start": lambda: {"heal": number(r["heal"], self.cols, 1)},
              "foe_turn_start": lambda: {"dmg": number(r["dmg"], self.cols, 1), "dtype": r["dt"], "ft": r["ft"],
                                         **({"stance": self.key(*r["stance"].split("."))} if r["stance"] else {})}}[on]()
        if on == "init" and not r["n"]:
            kw.pop("n", None)
        return SD.TRIG(on, self.key(ft["id"], r["id"]), r["name"] or ft["name"], **kw)

    def _aura(self, ft, r, meta):
        """Аура на союзников (turntables/auras.py): числа — по уровню и характеристикам её хозяина."""
        one = {"key": self.key(ft["id"], r["id"]), "name": r["name"] or ft["name"], "ft": r["ft"], "who": r["who"]}
        one.update({k: number(r[k], self.cols, 0) for k in ("save", "ac", "init") if not empty_num(r[k])})
        one.update({k: list(r[k]) for k in ("save_ab", "adv", "resist", "conds") if r[k]})
        if r["speed"]:
            one["speed"] = r["speed"]
        if r["dice"]:
            one.update(dice=rolled(r["dice"], "", self.cols), dt=r["dt"], per=r["per"])
        if r["stance"]:
            one["stance"] = self.key(*r["stance"].split("."))
        return {"aura": [one]}

    def _strike(self, ft, r, meta):
        a = {"name": r["name"], "damage": rolled(r["dice"], "", self.cols), "dtype": r["dt"], "ability": r["ability"] or self.dc}
        for k in ("range", "note", "save", "flat"):
            if r[k]:
                a[k] = r[k]
        if r["reach"] == "ranged":
            a["ranged"] = True
        if r["use"]:
            a["res"] = self.use(r)["res"]
        return {"attacks": [a]}

    def _mate(self, ft, r, meta):
        return {"mate": [{"key": self.key(ft["id"], r["id"]), "from": ft["name"], "dc": FD.dc(self.dc), **{k: r[k] for k in ("name", "kind", "speed", "ab", "traits", "senses", "note")},
                          "ac": number(r["ac"], self.cols, 1), "hp": number(r["hp"], self.cols, 1), "resist": ", ".join(CR.DTYPE_RU[x] for x in r["resist"]),
                          "immune": ", ".join(CR.DTYPE_RU[x] for x in r["immune"]), "acts": [dict(x, dice=rolled(x["dice"], "", self.cols) if x["dice"] else "") for x in r["acts"]]}]}

    def _beast(self, ft, r, meta):
        """Спутник со статблоком бестиария и прибавками к нему (companions.boosted)."""
        if not r["forms"]:          # кирпич ещё не заполнен, а примерка уже считает
            return {}
        plus = {k: number(r[k], self.cols, 0) for k in ("hp", "ac", "atk", "dmg", "save") if not empty_num(r[k])}
        return {"mate": [{"key": self.key(ft["id"], r["id"]), "from": ft["name"], "name": r["name"] or ft["name"], "forms": tuple(r["forms"]), "note": r["note"], "dc": FD.dc(self.dc),
                          **({"plus": plus} if plus else {}), **({"many": number(r["many"], self.cols, 1)} if not empty_num(r["many"]) else {}), **({"after": 1} if r["after"] else {})}]}

    def _shape(self, ft, r, meta):
        """Облики сверх зверей «Дикого облика» (shapes.extra)."""
        u, cr, cols = self.use(r), r["cr"], self.cols
        if not (r["ids"] or r["types"] and cr):
            return {}
        who = {"ids": list(r["ids"])} if r["by"] == "ids" else {"types": list(r["types"]), "cr": lambda c: CN.cr(CN.word(cr, c, cols) or 0)}
        return {"shapes": [{"name": r["name"] or ft["name"], "n": r["n"], **who, **({"res": u["res"], "n_res": u.get("n", 1)} if u else {}),
                            **({"mins": number(r["mins"], self.cols, 1)} if not empty_num(r["mins"]) else {})}]}

    def _sadd(self, ft, r, meta):
        """Прибавка к заклинаниям (spell_adds.py): к урону и лечению — в окне «Действие», к атаке и Сложности — везде, где их видно."""
        if empty_num(r["n"]) and not r["dice"] and not r["per"]:
            return {}
        one, u = {"key": self.key(ft["id"], r["id"]), "name": r["name"] or ft["name"]}, self.use(r)
        if r["to"] in ("hit", "dc"):
            one[r["to"]] = number(r["n"], self.cols)
        else:
            one.update({"to": "heal"} if r["to"] == "heal" else {})
            one.update({"n": number(r["n"], self.cols, 0)} if not empty_num(r["n"]) else {})
            one.update({"dice": rolled(r["dice"], "", self.cols)} if r["dice"] else {})
            one.update({k: r[k] for k in ("per", "dt", "dts") if r[k]})
            one.update({r["how"]: True} if r["how"] else {})
        one.update({"cantrip": True} if r["what"] == "cantrip" else {"lv": 1} if r["what"] == "lv" else {})
        if r["own"]:
            one["cls"] = lambda c: c.cid
        if r["schools"]:
            one["schools"] = list(r["schools"])
        if r["names"]:
            from turntables import homebrew as HB
            one["en"] = [HB._spell_en(n) for n in r["names"] if HB._spell_en(n)]
        one.update(self.need_of(r))
        if r["opt"]:
            one.update(opt=True, **({"res": u["res"], "n_res": u.get("n", 1)} if u else {}), **({"turn": 1} if r["turn"] else {}))
        return {"spell_add": [one]}

    def _pierce(self, ft, r, meta):
        """Урон, которому сопротивление (и иммунитет) цели не помеха (combat_rules.through)."""
        return {"pierce": [{"when": r["when"], "name": ft["name"], **({"dt": ", ".join(CR.DTYPE_RU[x] for x in r["dts"])} if r["dts"] else {}), **({"imm": 1} if r["imm"] else {}), **self.need_of(r)}]}

    def _spells(self, ft, r, meta):
        from turntables import homebrew as HB
        rows = {}
        for x in r["rows"]:
            rows.setdefault(max(x["lvl"], ft["lvl"]), []).extend(HB._spell_en(n) for n in x["names"] if HB._spell_en(n))
        if r["way"] == "always":
            return {"always": rows}
        key, out = self.key(ft["id"], r["id"]), {"spells": rows}
        ways = FE._ways({"way": r["way"]}, key, 1)
        out["spells_cast"] = {n: ways if D.spell_by_en(n)["level"] else ["free"] for lst in rows.values() for n in lst}
        if isinstance(ways[0], dict):
            out["spells_cast"] = {}
            for lv, lst in rows.items():
                for i, n in enumerate(lst):
                    sp, k = D.spell_by_en(n), f"{key}_{lv}_{i}"
                    out["spells_cast"][n] = FE._ways({"way": r["way"]}, k, sp["level"])
                    if sp["level"]:
                        out.setdefault("later", []).append((lv, (k, f"{ft['name']}: {sp['name']}", 1, r["way"].partition("_")[0])))
        later = out.pop("later", [])
        if later:              # счётчик заклинания появляется вместе с ним
            out["res"] = [(k, name, (lambda c, a=lv: 1 if c.lvl >= a else 0), rs) for lv, (k, name, _n, rs) in later]
        return out

    def _spellpick(self, ft, r, meta):
        key = self.key(ft["id"], r["id"])
        level = r["level"] if r["level"] == "max" else int(r["level"])
        spec = {"name": r["name"] or ft["name"], "type": "spell", "level": level}
        if r["cls"]:
            spec["classes"] = list(r["cls"])
        if r["school"]:
            spec["school"] = list(r["school"])
        if r["rest"]:
            spec["again"] = r["rest"]
        if r["way"]:
            spec["cast"] = FE._ways({"way": r["way"]}, key, 1 if level == "max" else level)
        self.sets[key] = spec
        meta.setdefault("picks", []).append(CO.P(key, r["n"]))
        if r["way"].partition("_")[0] in ("long", "short") and level != 0:
            return {"res": [(key, spec["name"], r["n"], r["way"].partition("_")[0])]}

    def _expanded(self, ft, r, meta):
        from turntables import homebrew as HB
        rows = {}
        for x in r["rows"]:
            rows.setdefault(x["lvl"], []).extend(HB._spell_en(n) for n in x["names"] if HB._spell_en(n))
        return {"expanded": rows}

    def _prof(self, ft, r, meta):
        from turntables import proficiencies as P
        known, fx = P.index(), {}
        names = [known[x]["name"] for x in r["fixed"] if x in known and known[x]["kind"] not in ("skill", "weapon")]
        skills = [x[6:] for x in r["fixed"] if x.startswith("skill:")]
        weapons = [x[7:] for x in r["fixed"] if x.startswith("weapon:") and x[7:] not in ("simple", "martial")]
        if names:
            fx["prof"] = names
        if skills:
            fx["skills"] = skills
        if weapons:
            fx["weapons"] = weapons
        if "weapon:martial" in r["fixed"]:
            fx["martial"] = True
        if r["fixed"]:
            meta["grants"] = (meta.get("grants") or []) + r["fixed"]
        if r["saves"]:
            fx["saves"] = r["saves"]
        if r["skill_n"]:
            key = self.key(ft["id"], r["id"])
            self.sets[key] = {"name": f"{ft['name']}: навыки", "type": "skill", "mode": "prof", **({"from": r["skills"]} if r["skills"] else {})}
            meta.setdefault("picks", []).append(CO.P(key, r["skill_n"]))
        if r["expert_n"]:
            meta.update(kind="expertise", n=r["expert_n"])
        return fx

    def _num(self, ft, r, meta):
        get, what = number(r["v"], self.cols), r["what"]
        if what in MOVE:
            return {"move": [lambda c: f"{MOVE[what]} {get(c)} фт. ({ft['name']})"]}
        if what in SENSE:
            return {"senses": [lambda c: f"{SENSE[what]} {get(c)} фт. ({ft['name']})"]}
        return {what: get if what != "hp_lvl" else r["v"]["plus"] if r["v"].get("k") == "n" else PerLevel(r["v"], self.cols)}

    def _ac(self, ft, r, meta):
        return {"ac_unarmored": [(r["base"], list(r["abs"]), r["shield"])]}

    def _defence(self, ft, r, meta):
        out, ru, conds = {}, CR.DTYPE_RU, {c["id"]: c["name"].lower() for c in CONDS}
        if r["resist"]:
            out["resist"] = [", ".join(ru[x] for x in r["resist"]) + f" ({ft['name']})"]
        if r["immune"] or r["conds"]:
            out["immune"] = [", ".join([ru[x] for x in r["immune"]] + [conds[x] for x in r["conds"] if x in conds])]
        return out

    def _note(self, ft, r, meta):
        out = {}
        for x in r["rows"]:
            out.setdefault(x["to"], []).append(x["text"])
        return {"notes": out}

    def _atk(self, ft, r, meta):
        out = {}
        if r["n"]:
            self.attacks.append((ft["lvl"], int(r["n"])))
        crit = {}
        if r["crit"] and (r["crit_when"] != "hand" or r["crit_need"] or r["crit_vs"]):          # не всегда: ярость, вид атаки или цели
            crit = {"crits": [{"from": int(r["crit"]), "when": r["crit_when"], "name": ft["name"], **self.need_of(r, "crit_need"), **({"vs": tuple(r["crit_vs"])} if r["crit_vs"] else {})}]}
        elif r["crit"]:
            out["crit"] = int(r["crit"])
        if r["ability"]:
            out["alt"] = [(r["ability"], "weapon")]
        fx = {**({"atk": out} if out else {}), **crit}
        if r["magic"]:
            fx["notes"] = {"atk": "удары считаются магическими"}
        return fx

    def _counts(self, n, lvl):
        """Сколько вариантов: число или рост → [P-добавки (сколько, с уровня)]."""
        if not isinstance(n, dict):
            return [(n, None)]
        out, have = [], 0
        for lv, total in n["by"]:
            if total > have:
                out.append((total - have, lv if lv > lvl else None))
                have = total
        return out

    def _pick(self, ft, r, meta):
        key = self.key(ft["id"], r["id"])
        items = []
        for x in r["items"]:
            one = Maker(f"{key}_{x['id']}", self.cols, self.dc)
            one.names, one.key = self.names, lambda fid, bid, p=f"{key}_{x['id']}", me=self: f"{p}_{bid}" if fid == "u0" else me.key(fid, bid)
            sub = one.feature({"id": "u0", "name": x["name"], "lvl": x["lvl"], "blocks": x["blocks"]}) if x["blocks"] else {}
            items.append({"id": x["id"], "name": x["name"], "desc": x["desc"], "src": "", **_look(x["blocks"]), **({"fx": sub["fx"]} if sub.get("fx") else {}),
                          **({"req": {"lvl": x["lvl"]}} if x["lvl"] > 1 else {})})
        self.sets[key] = {"name": r["name"] or ft["name"], "type": "opt", "items": items, "by_id": {i["id"]: i for i in items}, **({"again": r["rest"]} if r["rest"] else {})}
        meta.setdefault("picks", []).extend(CO.P(key, n, **({"lvl": lv} if lv else {})) for n, lv in self._counts(r["n"], ft["lvl"]))

    def _bookpick(self, ft, r, meta):
        meta.setdefault("picks", []).extend(CO.P(r["set"], n, **({"lvl": lv} if lv else {})) for n, lv in self._counts(r["n"], ft["lvl"]))

    def _grow(self, ft, r, meta):
        v = r["v"]
        rows = self.cols.get(v["col"]) if isinstance(v, dict) and "col" in v else None
        vals = [("" if L < ft["lvl"] else (rows[L - 1] if rows else str(at_level(v["by"], L) if isinstance(v, dict) else v))) for L in range(1, 21)]
        self.grow.append((r["name"], vals))
