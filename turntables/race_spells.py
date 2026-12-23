"""Сл и атака расовых заклинаний: от характеристики, которую называет раса (у тифлинга — Харизма), какой бы класс ни был
у героя. У героя без магии класса это единственные числа заклинаний на листе (calc["race_spell"]).
Где берутся: окно «Действие» и подпись заклинания в листе — hero_gifts.nums, реакция — turntables/reactions.py."""
from turntables import race_copy

# (раса, подраса) → характеристика из текста особенности. Где раса предлагает выбрать самому (грацеза, флорены) или молчит,
# и у своих рас Мастера берётся лучшая из Интеллекта, Мудрости и Харизмы. У рас из races_more.py характеристика — в записи, поле cast
AB = {("tiefling", ""): "cha", ("elf", "high"): "int", ("elf", "drow"): "cha", ("gnome", "forest"): "int", ("aasimar", ""): "cha",
      ("triton", ""): "cha", ("firbolg", ""): "wis", ("gobbok", ""): "cha", **{("genasi", s): "con" for s in ("air", "earth", "fire", "water")}}
NAMES = {"dex": "Ловкость", "con": "Телосложение", "int": "Интеллект", "wis": "Мудрость", "cha": "Харизма"}


def build(race, sub, level, chosen, scores, prof, spell, picked):
    """{id заклинания: {"ability", "dc", "attack"}} по расе и подрасе без убранного у героя (hero_gifts.strip).
    spell — числа заклинаний класса или None, picked — заклинания, выбранные героем от класса."""
    from turntables import dnd_data as D
    out = {}
    for src in filter(None, (race, sub)):
        ids = [s["id"] for lv, names in (src.get("innate") or {}).items() if int(lv) <= level for s in map(D.spell_by_en, names) if s]
        ids += [i for p in src.get("picks") or [] if p["set"].startswith("race_") for i in chosen.get(p["set"]) or []]
        if not ids:
            continue
        ab = src["cast"] if "cast" in src else AB.get((race_copy.kind_of(race), src["id"] if src is sub else ""))
        if not ab:
            ab = max(("int", "wis", "cha"), key=lambda a: (scores[a], bool(spell) and spell["ability"] == NAMES[a]))
        m = D.mod(scores[ab]) + prof
        for i in ids:
            if not (spell and i in picked and i in D.SPELLS_BY_ID and D.SPELLS_BY_ID[i]["level"] == 0):    # заговор взят и от класса
                out[i] = {"ability": NAMES[ab], "dc": 8 + m, "attack": D.fmt_mod(m)}
    return out
