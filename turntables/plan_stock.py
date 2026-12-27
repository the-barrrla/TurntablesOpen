"""Кто и что ждёт героев в построенном подземелье: враги под отряд, клад по опасности, ловушки по уровню.

План (static/plan/gen.js) ставит только места: враг, главный враг, клад, ловушка — и силу каждого (1–3). Здесь они получают
имена и числа: существа — из бестиария сайта по теме, клад — по тем же таблицам, что «Клад» (turntables/generators.py),
ловушки — по тем же правилам, что ширма (turntables/trap_rules.py).
"""
import random

from . import bestiary
from . import generators as G
from . import trap_rules as TR
from . import vtt_geom
from . import vtt_prep as VP

# тема → (местность генератора встреч, виды существ из неё, имена сверх того)
FOES = {
    "mix": (("dungeon",), None, ""),
    "crypt": (("dungeon",), {"undead"}, "Культист; Фанатик культа; Оживлённые доспехи; Летающий меч; Гигантская крыса; Стая крыс; Рой пауков; Горгулья; Плотяной голем; Каменный голем"),
    "prison": ((), set(), """Бандит; Капитан бандитов; Головорез; Стражник; Ветеран; Мастиф; Гоблин; Хобгоблин; Багбир; Орк; Огр; Дуэргар; Гигантская крыса; Стая крыс;
        Скелет; Зомби; Привидение; Тень; Мимик; Берсерк; Гладиатор; Ассасин; Тролль; Минотавр; Оживлённые доспехи"""),
    "temple": ((), set(), """Культист; Фанатик культа; Послушник; Жрец; Маг; Архимаг; Бес; Квазит; Горгулья; Оживлённые доспехи; Летающий меч; Страж-щитоносец;
        Каменный голем; Глиняный голем; Железный голем; Нага-страж; Нага-дух; Адская гончая; Скелет; Тень; Спектр; Мумия; Лорд мумий; Медуза"""),
    "mine": ((), set(), """Кобольд; Гоблин; Багбир; Дуэргар; Гримлок; Ржавник; Тёмная мантия; Грик; Ропер; Зорн; Бюлет; Анхег; Земляной элементаль; Магмин; Азер; Саламандра;
        Гигантская летучая мышь; Стая летучих мышей; Гигантский паук; Огр; Тролль; Каменный великан; Чёрный пудинг; Охряное желе; Пурпурный червь"""),
    "lair": ((), set(), """Гигантский паук; Рой пауков; Эттеркап; Фазовый паук; Гигантская многоножка; Гигантская крыса; Лютый волк; Ворг; Гоблин; Багбир; Орк; Гнолл; Огр; Тролль; Эттин;
        Минотавр; Совомедведь; Мантикора; Василиск; Бехир; Химера; Гидра; Виверна; Холмовой великан; Гарпия; Стирж; Кокатрикс"""),
    "cave": (("dungeon",), {"monstrosity", "aberration", "ooze", "beast", "plant"}, "Гигантская летучая мышь; Стая летучих мышей; Тёмная мантия; Гримлок; Кобольд; Гоблин; Тролль; Огр; Земляной элементаль; Бурый медведь"),
    "sewer": ((), set(), """Гигантская крыса; Стая крыс; Крыса-оборотень (гибрид); Отиуг; Серая слизь; Охряное желе; Чёрный пудинг; Желатиновый куб; Крокодил; Гигантский крокодил; Бандит; Головорез;
        Капитан бандитов; Культист; Фанатик культа; Гуль; Вурдалак; Гигантская жаба; Гигантская многоножка; Рой насекомых; Клубок ядовитых змей; Бормочущий рот; Доппельгангер; Чуул"""),
    "ship": ((), set(), "Бандит; Капитан бандитов; Головорез; Разведчик; Берсерк; Сахуагин; Мерроу; Гигантский краб; Гигантская крыса; Стая крыс; Гарпия; Ветеран; Маг; Чуул; Морская карга; Гигантский осьминог"),
    "ghostship": ((), set(), "Скелет; Зомби; Гуль; Вурдалак; Тень; Привидение; Призрак; Спектр; Полтергейст; Баньши; Умертвие; Блуждающий огонёк; Летающий меч; Гигантский краб; Рой пауков"),
    "castle": ((), set(), "Стражник; Рыцарь; Ветеран; Дворянин; Гладиатор; Мастиф; Маг; Жрец; Бандит; Головорез; Капитан бандитов; Хобгоблин; Орк; Огр; Оживлённые доспехи; Горгулья; Привидение; Отродье вампира; Архимаг"),
    "castleruin": ((), set(), "Скелет; Зомби; Гуль; Вурдалак; Тень; Привидение; Призрак; Спектр; Полтергейст; Баньши; Умертвие; Отродье вампира; Горгулья; Оживлённые доспехи; Летающий меч; Гигантский паук; Стая летучих мышей; Стая крыс"),
    "house": ((), set(), "Бандит; Головорез; Капитан бандитов; Шпион; Культист; Гигантская крыса; Стая крыс; Мастиф; Привидение; Мимик; Летающий меч; Удушающий ковёр; Доппельгангер; Ассасин; Отродье вампира"),
}
ROADS = {"road": ("plain", "forest"), "forest": ("forest",), "swamp": ("swamp",), "mountain": ("mountain",), "coast": ("coast",), "desert": ("desert",), "snow": ("arctic",),
         "field": ("plain",), "ruins": ("dungeon",), "ford": ("forest", "plain"), "gorge": ("mountain",), "camp": ("forest", "plain"), "cross": ("plain", "forest"), "bridge": ("mountain", "forest")}
THREAT = {1: "лёгкая", 2: "средняя", 3: "сложная"}

# ловушка: название, что замечает герой, темы (пусто — любые), как устроена, числа. rank в числах — от силы места и уровня отряда
TRAPS = [
    ("Яма под плитой", "Одна плита сидит ниже соседних, пыль по её краям осыпалась в щель.", "", {"how": "mech", "ab": "dex", "ok": "none", "fall": 1}),
    ("Дротики из стены", "В стене ряд отверстий толщиной с палец.", "mix crypt temple prison castle castleruin", {"how": "mech", "ab": "dex", "dt": "pierce"}),
    ("Лезвие-маятник", "Поперёк прохода в полу и потолке прорезана тонкая щель.", "mix crypt temple castle castleruin", {"how": "mech", "ab": "dex", "dt": "slash"}),
    ("Обвал свода", "Подпорка надломлена, с потолка сыплется крошка.", "mine cave lair", {"how": "mech", "ab": "dex", "dt": "bludg"}),
    ("Сеть с потолка", "Под потолком висит свёрнутая сеть, верёвка от неё уходит к полу.", "lair mine prison ship ghostship sewer", {"how": "mech", "ab": "dex", "cond": "restrained"}),
    ("Капкан под мусором", "Из-под сора выглядывает зубец ржавого железа.", "lair mine cave prison", {"how": "mech", "ab": "dex", "dt": "pierce", "cond": "restrained"}),
    ("Огненная руна", "На полу едва тлеет выжженный знак.", "mix temple crypt castle castleruin", {"how": "magic", "find": "inv", "ab": "dex", "dt": "fire"}),
    ("Сонный газ", "Пахнет приторно, у самого пола стелется дымка.", "mix prison temple sewer", {"how": "mech", "ab": "con", "ok": "none", "dt": "poison", "cond": "poisoned"}),
    ("Руки из-под плит", "Камни пола шевелятся, между ними торчат костяшки пальцев.", "crypt castleruin", {"how": "magic", "ab": "str", "dt": "necrotic", "cond": "restrained"}),
    ("Проклятая надпись", "Буквы на стене складываются в имя того, кто на них смотрит.", "crypt temple ghostship castleruin", {"how": "magic", "find": "inv", "ab": "wis", "dt": "psychic", "cond": "frightened"}),
    ("Облако спор", "Шляпки грибов раздуты и дрожат от шагов.", "cave lair sewer", {"how": "mech", "ab": "con", "dt": "poison", "cond": "poisoned"}),
    ("Падающая решётка", "Над проходом в потолке видны острия.", "prison castle castleruin mix sewer", {"how": "mech", "ab": "dex", "dt": "pierce"}),
    ("Прогнившие доски", "Доски под ногами серые и мягкие.", "house ship ghostship mine castleruin", {"how": "mech", "ab": "dex", "ok": "none", "fall": 1}),
    ("Качающееся бревно", "Верёвка натянута на высоте щиколотки.", "wild", {"how": "mech", "ab": "dex", "dt": "bludg"}),
]
CHEST = [
    ("Игла в замке", "У скважины блестит кончик иглы.", {"how": "mech", "ab": "con", "dt": "poison", "cond": "poisoned"}),
    ("Огненный глиф на крышке", "На крышке сундука проступает знак.", {"how": "magic", "find": "inv", "ab": "dex", "dt": "fire"}),
    ("Плита перед сундуком", "Плита перед сундуком чуть приподнята.", {"how": "mech", "ab": "dex", "dt": "pierce"}),
]
DMG = ((17, "18к10"), (11, "10к10"), (5, "4к10"), (0, "2к10"))          # опасная ловушка по уровню отряда, Руководство Мастера
SMALL = [("Факел", 5), ("Верёвка пеньковая (50 футов)", 1), ("Масло (фляга)", 2), ("Рационы (1 день)", 4), ("Свеча", 8), ("Мел (1 кусочек)", 3)]


def pool(theme):
    """Существа темы: [{ref, name, xp, cells, type}] — от слабых к сильным."""
    if theme in ROADS:
        ms = {m["name"]: m for t in ROADS[theme] for m in G.terrain_creatures(t)}
    else:
        terr, kinds, names = FOES.get(theme) or FOES["mix"]
        by = {m["name"]: m for m in bestiary.SRD}
        ms = {m["name"]: m for t in terr for m in G.terrain_creatures(t) if kinds is None or m.get("type_key") in kinds}
        ms.update({n: by[n] for n in (" ".join(x.split()) for x in names.split(";")) if n in by})
    from .vtt import size_key
    out = [{"ref": bestiary.ref_of(m), "name": bestiary.table_name(m), "xp": G.mon_xp(m), "k": max(1, int(vtt_geom.SIZES.get(size_key(m.get("size")) or "medium", 1)))} for m in ms.values()]
    return sorted((m for m in out if m["xp"]), key=lambda m: (m["xp"], m["name"]))


def _fits(m, n, room):
    return n * m["k"] * m["k"] <= max(1, room * .6)


def _lone(ms, levels, room):
    """Кто в одиночку сложен для отряда или смертелен, но в меру: не больше полутора порогов."""
    out = []
    for m in ms:
        d = VP.difficulty([m["xp"]], levels)
        if d["rank"] >= 3 and d["adjusted"] <= 1.5 * d["thresholds"][3] and _fits(m, 1, room):
            out.append(m)
    return out


def foes(theme, spots, levels, seed=0):
    """Подбор врагов: spots — [{i, k, v, room (свободных клеток)}] → {i: [(ref, сколько, имя)]}. В одном подземелье живёт одно племя
    и несколько одиночек, поэтому половина мест — у «своих», остальное делят ещё четыре вида. Главный враг — один сильный."""
    R, ms, out = random.Random(seed), pool(theme), {}
    if not ms or not levels:
        return out

    def ways(rank, room, group=False):
        return [(m, n) for m in ms for n in [G.group_for(m["xp"], levels, rank)] if n and n <= 8 and _fits(m, n, room) and (not group or n > 1)]
    folk = ways(2, 40, group=True) or ways(1, 40, group=True)
    clan = R.choice(folk)[0]["ref"] if folk else ""
    side = {m["ref"] for m, _ in R.sample(ways(2, 40), min(5, len(ways(2, 40))))}
    for s in sorted(spots, key=lambda s: s["i"]):
        room = max(1, s.get("room") or 1)
        if s["k"] == "boss":
            one = _lone(ms, levels, room) or _lone(pool("mix"), levels, room)
            if not one:                         # сильнее отряда никого нет: двое самых крепких
                m = next((m for m in reversed(ms) if _fits(m, 2, room)), ms[-1])
                out[s["i"]] = [(m["ref"], 2, m["name"])]
                continue
            top = sorted(one, key=lambda m: -m["xp"])[:max(3, len(one) // 3)]
            boss = R.choice(top)
            got = [(boss["ref"], 1, boss["name"])]
            own = next((m for m in ms if m["ref"] == clan), None)
            if own and own["ref"] != boss["ref"] and own["xp"] * 8 <= boss["xp"] and room > 12:          # свита из своих
                got.append((own["ref"], 2, own["name"]))
            out[s["i"]] = got
            continue
        for rank in dict.fromkeys((max(1, min(3, s.get("v") or 1)), 2, 1, 3)):
            all_ = ways(rank, room)
            if not all_:
                continue
            pick = [w for w in all_ if w[0]["ref"] == clan] if R.random() < .5 else [w for w in all_ if w[0]["ref"] in side]
            m, n = R.choice(pick or all_)
            out[s["i"]] = [(m["ref"], n, m["name"])]
            break
        else:                                   # отряд сильнее всех, кто здесь водится: самые крепкие, сколько поместится
            m = R.choice([m for m in ms if _fits(m, 1, room)][-4:] or ms[-1:])
            out[s["i"]] = [(m["ref"], max(1, min(6, int(room * .6 / (m["k"] * m["k"])))), m["name"])]
    return out


def wander(theme, levels, room=30, seed=None):
    """Бродячие чудовища: одна лёгкая или средняя группа этой темы → (ref, сколько, имя) или None."""
    R = random.Random(seed)
    got = foes(theme, [{"i": 1, "k": "foe", "v": R.choice((1, 1, 2)), "room": room}], levels, R.random())
    return got[1][0] if got.get(1) else None


def cache(v, levels, classes=(), seed=0):
    """Содержимое сундука: v 3 — клад целиком, 2 — треть монет и, если повезёт, предмет, 1 — кошелёк и мелочи. → (монеты, [[имя, кол-во]])"""
    R, heroes, tier = random.Random(seed), max(1, len(levels)) if levels else G.BASE_HEROES, G.tier_for(levels)

    def roll(dice):
        n, _, die = dice.partition("к")
        return sum(R.randint(1, int(die)) for _ in range(int(n or 1)))
    rolls = [roll(d) for d, _, _ in G.HOARD[tier]["coins"]]
    res = G.hoard(tier, heroes, rolls, R.randint(1, 100) if v >= 3 else None, R.randint(1, 100) if v >= 3 or v == 2 and R.random() < .5 else None, classes)
    share = {3: 1, 2: .3}.get(v, .08)
    coins = {k: int(n * share) for k, n in res["coins"].items() if int(n * share) > 0}
    items = []
    for r in res["rows"]:
        name = r["name"]
        if r.get("spells"):
            names = r["spells"]["fit"] or r["spells"]["rest"]
            name = f"Свиток заклинания «{R.choice(names)}»" if names else name
        elif r.get("pick"):
            name = R.choice(r["pick"])["v"]
        items.append([name[:100], max(1, int(r["qty"]))])
    if v < 3 and not items:
        items = [[n, R.randint(1, top)] for n, top in R.sample(SMALL, 2)]
    return coins, items


def trap(theme, v, levels, nums, seed=0, chest=False):
    """Ловушка места: свойства для слоя «Тайное» на поле (turntables/vtt_secret.py)."""
    R = random.Random(seed)
    lvl = sum(levels) / len(levels) if levels else 1
    near = [t for t in TRAPS if not t[2] or theme in t[2].split() or (theme in ROADS and t[2] == "wild")]
    name, text, d = R.choice(CHEST) if chest else (lambda t: (t[0], t[1], t[3]))(R.choice(near))
    d = dict(d)
    step = next(i for i, (lo, _) in enumerate(reversed(DMG)) if lvl < (list(reversed(DMG))[i + 1][0] if i + 1 < len(DMG) else 99))
    dc = 12 + min(3, step) + (1 if v > 1 else 0)
    d.update(find=d.get("find", "per"), dc=dc + R.choice((0, 1)), disarm=dc, save_dc=dc)
    if d.pop("fall", 0):
        d["depth"] = (10, 30, 60, 100)[step] if v < 2 else (20, 40, 80, 150)[step]
    elif d.get("dt"):
        d["dmg"] = next(x for lo, x in DMG if lvl >= lo)
        if d.get("cond"):                       # и ранит, и держит — урона вдвое меньше
            n, _, die = d["dmg"].partition("к")
            d["dmg"] = f"{max(1, int(n) // 2)}к{die}"
    return {"v": 1, "name": name, "text": text, "dc": d["dc"], "find": d["find"], "dc_disarm": d["disarm"], "effect": TR.effect(d, nums),
            "note": f"Обезвредить: {TR.DISARM[d['how']]}, Сл {d['disarm']}.", "stop": True, "state": "armed"}


def threat(xps, levels):
    """Слово опасности для строки «Кто где»."""
    return VP.difficulty(xps, levels)["word"] if xps and levels else ""
