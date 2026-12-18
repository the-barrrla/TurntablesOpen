"""Учебные герои для глав «Обучения»: по одному на класс, полностью готовые (без пометок «не выбрано»).
Здесь — только то, что важно для глав; языки, инструменты и прочие мелкие выборы скрипт добирает сам и пишет
готовые листы в turntables/learn_heroes.json. Запускать после правки этого списка или правил выбора:

    python tools/learn_heroes.py
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from turntables import class_options, dnd_data as D, proficiencies as P  # noqa: E402

PREFER = ["tool:dice-set", "tool:smiths-tools", "tool:lute", "tool:flute", "tool:drum", "tool:horn", "language:dwarvish", "language:elvish",
          "language:goblin", "language:draconic", "language:halfling", "language:sylvan", "tool:thieves-tools", "tool:herbalism-kit"]


def ab(*v):
    return dict(zip(("str", "dex", "con", "int", "wis", "cha"), v))


HEROES = {
    "fighter": dict(race="dwarf", subrace="mountain", background="soldier", level=3, subclass="champion", feats=["tough"],
                    abilities_base=ab(15, 13, 14, 8, 12, 10), skills=["perception", "survival"], choices={"fstyle": ["dueling"]}),
    "rogue": dict(race="halfling", subrace="lightfoot", background="urchin", level=2, feats=["lucky"], abilities_base=ab(8, 15, 13, 12, 14, 10),
                  skills=["acrobatics", "perception", "investigation", "deception"], expertise=["stealth", "perception"]),
    "wizard": dict(race="elf", subrace="high", background="sage", level=3, subclass="evocation", feats=["war_caster"],
                   abilities_base=ab(8, 14, 13, 15, 12, 10), skills=["insight", "investigation"], choices={"race_cantrip": ["light"]},
                   spell_ids=["fire-bolt", "mage-hand", "prestidigitation", "magic-missile", "shield", "burning-hands", "detect-magic", "find-familiar",
                              "sleep", "mage-armor", "identify", "web", "misty-step", "scorching-ray"],
                   prepared_ids=["magic-missile", "shield", "burning-hands", "sleep", "web", "misty-step"]),
    "cleric": dict(race="dwarf", subrace="hill", background="acolyte", level=3, subclass="life", feats=["healer"],
                   abilities_base=ab(14, 10, 13, 8, 15, 12), skills=["medicine", "history"], spell_ids=["guidance", "sacred-flame", "light"],
                   prepared_ids=["healing-word", "guiding-bolt", "shield-of-faith", "command", "aid", "hold-person"]),
    "barbarian": dict(race="half-orc", background="outlander", level=2, feats=["gwm"], abilities_base=ab(15, 13, 14, 8, 12, 10),
                      skills=["perception", "nature"]),
    "druid": dict(race="elf", subrace="wood", background="hermit", level=2, subclass="moon", feats=["observant"],
                  abilities_base=ab(10, 14, 13, 12, 15, 8), skills=["nature", "perception"], spell_ids=["druidcraft", "shillelagh"],
                  prepared_ids=["healing-word", "entangle", "faerie-fire", "goodberry", "thunderwave"]),
    "ranger": dict(race="elf", subrace="wood", background="outlander", level=1, feats=["alert"], abilities_base=ab(12, 15, 13, 10, 14, 8),
                   skills=["stealth", "perception", "nature"], choices={"favored_enemy": ["beasts"], "favored_terrain": ["forest"]}),
    "bard": dict(race="half-elf", background="entertainer", level=2, feats=["actor"], abilities_base=ab(8, 14, 13, 10, 12, 15),
                 race_ability_choices=["dex", "con"], skills=["persuasion", "deception", "insight"],
                 spell_ids=["vicious-mockery", "minor-illusion", "healing-word", "faerie-fire", "charm-person", "heroism", "dissonant-whispers"]),
}


def complete(cls, spec):
    """Готовый лист: мелкие обязательные выборы (языки, инструменты, замены) — первые подходящие."""
    data = dict({"class": cls, "ability_method": "standard", "alignment": "ng", "choices": {}}, **spec)
    data["abilities_extra"] = ab(0, 0, 0, 0, 0, 0)
    for _ in range(12):
        data = P.clean(data)
        res = P.resolve(data)
        if not res["pending"]:
            break
        choice = next(c for c in res["choices"] if c["id"] == res["pending"][0]["id"])
        free = [x for x in choice["pool"] if x not in res["owned"]]
        free.sort(key=lambda x: PREFER.index(x) if x in PREFER else 99)
        data["proficiency_choices"] = dict(data["proficiency_choices"], **{choice["id"]: (choice["selected"] + free)[:choice["n"]]})
    return data


if __name__ == "__main__":
    out = {cls: complete(cls, spec) for cls, spec in HEROES.items()}
    path = os.path.join(ROOT, "turntables", "learn_heroes.json")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print(f"{len(out)} героев → {os.path.relpath(path, ROOT)}")
