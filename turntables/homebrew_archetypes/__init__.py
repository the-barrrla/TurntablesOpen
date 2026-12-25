"""Архетипы homebrew: подклассы из книг других авторов.

По файлу на класс: rogue.py, fighter.py… В каждом — SUBS (подклассы) и, если нужно, SETS (наборы вариантов для выбора).
Описания — пересказ своими словами; у подкласса есть книга (src) и ссылка на страницу, по которой он сверен (url).
Механика — теми же кирпичами, что у книжных подклассов (HIT, REACT, ACT, STANCE, TRIG в subclasses_data.py); чего движок не
умеет, остаётся текстом и записано в docs/reports/homebrew-archetypes/MISSING.md.

У таких подклассов hb=True: по умолчанию они в кампании выключены, Мастер включает книгу или архетип (turntables/book_rules.py).
"""
from importlib import import_module

# код книги → (id в настройках кампании, название)
BOOKS = {
    "SGEH": ("hb-sgeh", "Steinhardt's Guide to the Eldritch Hunt"),
    "MHH": ("hb-mhh", "Midgard Heroes Handbook"),
    "GHPG": ("hb-ghpg", "Grim Hollow: The Players Guide"),
    "MoMi": ("hb-mm", "Morgrave Miscellany"),
    "ExE": ("hb-exe", "Exploring Eberron"),
    "CoE": ("hb-coe", "Chronicles of Eberron"),
    "SCPC": ("hb-scpc", "Sprouting Chaos Player's Companion"),
    "TDCSR": ("hb-tdcsr", "Tal'Dorei Campaign Setting Reborn"),
    "TDCG": ("hb-tdcg", "Tal'Dorei Campaign Guide"),
    "HBCS": ("hb-hcs", "Humblewood Campaign Setting"),
    "LoR": ("hb-lor", "Legends of Runeterra: Dark Tides of Bilgewater"),
    "CoN": ("hb-con", "Chronicles of Naimiria"),
    "CR": ("hb-crit", "Critical Role (Matt Mercer)"),
    "OotDL": ("hb-odl", "Odyssey of the Dragonlords"),
    "DMIM": ("hb-dmim", "Dread Metrol: Into the Mists"),
    "MuFo": ("hb-mf", "Mundus Forge"),
    "GoH": ("hb-sg", "Сады Гесперид"),
    "HB": ("hb-x", "Без книги (dnd.su)"),
}
BOOK_IDS = {src: bid for src, (bid, _) in BOOKS.items()}
BOOK_NAMES = {bid: name for bid, name in BOOKS.values()}

MODULES = ("rogue", "artificer", "barbarian", "monk", "paladin", "druid", "ranger", "bard", "sorcerer", "warlock", "fighter", "wizard", "cleric")                       # готовые классы: по мере добавления

PAGES = {"artificer": "137-artificer", "barbarian": "87-barbarian", "bard": "88-bard", "cleric": "89-cleric", "druid": "90-druid",
         "fighter": "91-fighter", "monk": "93-monk", "paladin": "94-paladin", "ranger": "97-ranger", "rogue": "99-rogue",
         "sorcerer": "101-sorcerer", "warlock": "104-warlock", "wizard": "105-wizard"}


def H(lvl, name, brief, full="", **meta):
    """Умение: краткая строка для листа и полный текст для справочника (нет — та же строка). miss — что здесь должен бы
    делать сайт, но кирпича нет: из этих строк собирается docs/reports/homebrew-archetypes/MISSING.md (tools/homebrew_lists.py)."""
    for one in meta["fx"] if isinstance(meta.get("fx"), list) else [meta.get("fx") or {}]:
        for key, text in (one.get("notes") or {}).items():          # имя умения сайт ставит перед напоминанием сам
            if isinstance(text, str):
                one["notes"][key] = text.removesuffix(f" ({name})")
    return (lvl, name, full or brief, dict(meta, _brief=brief))


def A(id_, name, src, anchor, desc, features, **kw):
    """Архетип: src — код книги из BOOKS, anchor — место на странице класса dnd.su."""
    return dict(id=id_, name=name, src=src, anchor=anchor, desc=desc, features=features, hb=True, **kw)


def OPT(name, items, src, **kw):
    """Набор вариантов: items — [(id, название, описание[, fx[, req]])]; req — {"lvl", "sub", "pact", "chosen"} (class_options.item_req_ok)."""
    return dict({"name": name, "type": "opt", "items": [
        dict({"id": it[0], "name": it[1], "desc": it[2], "src": src}, **({"fx": it[3]} if len(it) > 3 and it[3] else {}), **({"req": it[4]} if len(it) > 4 and it[4] else {})) for it in items]}, **kw)


def COPY(name, of, only):
    """Выбор из книжного набора (боевой стиль, воззвание), который открывает вариант архетипа. Свой, необязательный: окно повышения не показывает
    вложенный выбор на том же уровне, где берут подкласс, а обязательный без поля не дал бы сохранить уровень — тогда его делают на листе."""
    return {"name": name, "type": "opt", "optional": True, "copy": (of, only)}


def gifts(options, subclasses, cid, lvl):
    """Варианты «умение другой традиции»: вариант — главное умение книжного подкласса на уровне lvl («Единый мастер»: традиции волшебника)."""
    out = []
    for sub in subclasses[cid]:
        rows = [f for f in sub["features"] if f[0] == lvl and not f[1].startswith("Мастер ")]
        if sub["src"] in BOOKS or not rows:
            continue
        kw = {k: v for f in rows[:1] if len(f) > 3 for k, v in f[3].items() if k in ("fx", "picks")}
        out.append(options.O(sub["id"], rows[0][1], f"{sub['name']}: " + " ".join(f[2] for f in rows), sub["src"], **kw))
    return out


def casters(D, CD):
    """Магия от подкласса (характеристика, чей список, сколько заговоров и заклинаний), вторая атака и книжные умения, которые архетип
    берёт себе: takes={"druid/moon|Облики круга": 2} (class_links.py). Зовёт book_rules.py, когда данные готовы."""
    if not hasattr(D, "SUB_MAGIC") or not hasattr(CD, "SUB_KNOWN"):
        return
    for cid in MODULES:
        for sub in import_module(f"{__name__}.{cid}").SUBS:
            twice = [f[0] for f in sub["features"] if f[1] == "Дополнительная атака"]
            if twice:
                CD.ATTACKS.setdefault(f"{cid}/{sub['id']}", ((twice[0], 2),))
            for feat, since in sub.get("takes", {}).items():
                CD.class_links.TAKEN.setdefault(f"{cid}/{sub['id']}", {})[feat] = (since, since)
            magic = sub.get("caster")
            if magic and sub["id"] not in D.SUB_MAGIC:
                D.SUB_MAGIC[sub["id"]] = (magic["ability"], magic["list"])
                CD.SUB_KNOWN[sub["id"]] = (magic["cantrips"], CD.THIRD_KNOWN)
                D.THIRD_CASTER_SUBCLASSES.append(sub["id"])


def install(subclasses, brief, options):
    """Добавляет архетипы к подклассам сайта: зовёт subclasses_data.py, когда книжным уже подставлены полные тексты."""
    options.SOURCES.update({src: name for src, (_, name) in BOOKS.items()})
    for cid in MODULES:
        mod = import_module(f"{__name__}.{cid}")
        for key, spec in getattr(mod, "SETS", {}).items():
            if key in options.OPTIONS:
                raise ValueError(f"Набор {key} уже есть")
            if spec.get("copy"):
                of, only = spec.pop("copy")
                spec["items"] = [i for i in options.OPTIONS[of]["items"] if i["id"] in only]
            if spec.get("from_sub"):
                spec["items"] = gifts(options, subclasses, *spec.pop("from_sub"))
            if spec["type"] == "opt":
                spec["by_id"] = {i["id"]: i for i in spec["items"]}
            options.OPTIONS[key] = spec
        for key, items in getattr(mod, "MORE", {}).items():          # варианты к книжному набору: воззвания покровителя
            options.OPTIONS[key]["items"].extend(items)
            options.OPTIONS[key]["by_id"].update({i["id"]: i for i in items})
        have = {s["id"] for s in subclasses[cid]}
        for sub in mod.SUBS:
            if sub["id"] in have:
                raise ValueError(f"Подкласс {cid}/{sub['id']} уже есть")
            sub["url"] = f"https://dnd.su/class/{PAGES[cid]}/#{sub.pop('anchor')}"
            rows = []
            for lvl, name, text, meta in sub["features"]:
                brief[(cid, sub["id"], lvl, name)] = meta.pop("_brief")
                rows.append((lvl, name, text, meta))
            sub["features"] = rows
            subclasses[cid].append(sub)


# ------------------------------------------------------------------ кирпичи, которых нет у книжных подклассов
DC = lambda ab: lambda c: 8 + c.prof + getattr(c, ab)          # noqa: E731  Сл = 8 + бонус мастерства + характеристика


def MATE(key, feat, name, ab_dc, **kw):
    """Спутник со статблоком (turntables/companions.py): ac, hp, speed, ab — шесть чисел, acts — [(название, кости, вид урона,
    что ещё)], traits — [(название, текст)]; в текстах {атака}, {Сл}, {БМ}, {ур}. ab_dc — от какой характеристики Сл и атака.
    forms — вместо статблока существа бестиария."""
    acts = [dict(zip(("name", "dice", "dt", "text"), x)) for x in kw.pop("acts", ())]
    traits = [{"name": n, "text": t} for n, t in kw.pop("traits", ())]
    base = {"kind": "", "speed": "30 фт.", "ab": [10] * 6, "resist": "", "immune": "", "senses": "", "note": ""}
    return {"mate": [dict(base, key=key, name=name, dc=DC(ab_dc), acts=acts, traits=traits, **{"from": feat}, **kw)]}


def AURA(key, name, ft, **kw):
    """Аура на союзников (turntables/auras.py): save, save_ab, init, ac, adv, resist, dice и dt; who — all или ally; stance."""
    return {"aura": [dict(key=key, name=name, ft=ft, who=kw.pop("who", "all"), **kw)]}


# варианты «вид урона на выбор»: (ключ, подпись, пометка)
DTS = [(k, n, "") for k, n in (("slash", "Рубящий"), ("pierce", "Колющий"), ("bludg", "Дробящий"), ("fire", "Огонь"), ("cold", "Холод"), ("lightning", "Электричество"), ("thunder", "Звук"),
                              ("acid", "Кислота"), ("poison", "Яд"), ("necrotic", "Некротический"), ("radiant", "Излучение"), ("force", "Силовое поле"), ("psychic", "Психический"))]


def CRIT(low, **kw):
    """Крит с low на к20 при условии (combat_rules.crit_from): when, need, vs, names."""
    return {"crits": [dict(kw, **{"from": low})]}


def TAG(key, name, fits, tag, **kw):
    """Вещь, которой умение даёт свойства до следующего выбора, — строка «Что дал отдых» (turntables/rest_choices.py)."""
    return {"tags": [dict(kw, key=key, name=name, fits=fits, tag=tag)]}


def ADD(key, name, **kw):
    """Прибавка к заклинаниям в окне «Действие» (turntables/spell_adds.py)."""
    return {"spell_add": [dict(kw, key=key, name=name)]}
