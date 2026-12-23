"""Наборы вариантов, которые выбирают заново после отдыха (окно «Что дал отдых», turntables/rest_choices.py).

Лежат рядом с остальными наборами (class_options.OPTIONS), поэтому выбранное сразу действует: сопротивления, скорости,
реакции и заклинания считаются там же, где и от прочих умений. Все наборы необязательные (optional): конструктор и
повышение уровня их не требуют. ref: False — в «Вариантах умений» справочника их нет: они описаны в самом умении.
rest: True — выбор делают только после отдыха, повышение уровня о нём не спрашивает.
"""
from turntables.fx_hits import DTYPE_STEMS

# Виды урона: id (как в combat_rules.DTYPE_RU) → название варианта
DAMAGE = (("acid", "Кислота", "кислота"), ("cold", "Холод", "холод"), ("fire", "Огонь", "огонь"), ("lightning", "Электричество", "электричество"),
          ("thunder", "Звук", "звук"), ("poison", "Яд", "яд"), ("necrotic", "Некротический", "некротический"), ("radiant", "Излучение", "излучение"),
          ("psychic", "Психический", "психический"), ("force", "Силовое поле", "силовое поле"), ("bludg", "Дробящий", "дробящий"),
          ("pierce", "Колющий", "колющий"), ("slash", "Рубящий", "рубящий"))
assert {i for i, _, _ in DAMAGE} <= {t for _, t in DTYPE_STEMS}
PHYS = ("bludg", "pierce", "slash")
SILVER = "кроме магического и посеребрённого оружия"


def _o(ident, name, desc, src, fx=None):
    out = {"id": ident, "name": name, "desc": desc, "src": src}
    return dict(out, fx=fx) if fx else out


def _resist(word, name, more=""):
    return {"resist": [f"{word} ({name}{', ' + more if more else ''})"]}


SEASONS = [
    _o("spring", "Весна", "Вместо себя переносите фейским шагом согласное существо рядом.", "MToF"),
    _o("summer", "Лето", "После фейского шага существа рядом получают урон огнём.", "MToF"),
    _o("autumn", "Осень", "После фейского шага до двух существ рядом могут быть очарованы вами.", "MToF"),
    _o("winter", "Зима", "До фейского шага существо рядом может испугаться вас.", "MToF"),
]
BEAST_SOUL = [
    _o("swim", "Плавание", "Плаваете со скоростью ходьбы и дышите под водой.", "TCoE", {"move": ["Плавание — как ходьба, дышит под водой (Звериная душа)"]}),
    _o("climb", "Лазанье", "Лазаете со скоростью ходьбы, даже по потолку, без проверок.", "TCoE",
       {"move": ["Лазанье — как ходьба, и по потолку (Звериная душа)"]}),
    _o("jump", "Прыжки", "Раз в ход прыжок длиннее на столько футов, сколько вышло на проверке Силы (Атлетика).", "TCoE",
       {"notes": {"sk:athletics": "раз в ход прыжок длиннее на итог проверки, фт. (Звериная душа)"}}),
]
OMEN = [
    _o("weal", "Благо", "Выпало чётное. Реакцией прибавляете 1к6 к броску атаки, проверке или спасброску существа в 30 футах.", "TCoE"),
    _o("woe", "Горе", "Выпало нечётное. Реакцией вычитаете 1к6 из броска атаки, проверки или спасброска существа в 30 футах.", "TCoE",
       {"react": [{"key": "cosmic_omen", "name": "Космическое знамение: горе", "on": "me ally", "effect": "minus", "die": "1к6", "res": "cosmic_omen",
                   "note": "существо в 30 фт."}]}),
]
FIEND = [_o(i, n, f"Сопротивление урону: {w}" + (f", {SILVER}." if i in PHYS else "."), "PHB",
            _resist(w, "Устойчивость исчадия", SILVER if i in PHYS else "")) for i, n, w in DAMAGE]
PLANAR = [_o(i, n, f"Сопротивление урону: {w}. Действует до следующего долгого отдыха.", "SatO", _resist(w, "Планарная адаптация"))
          for i, n, w in DAMAGE if i in ("acid", "cold", "fire")]

_day = {"optional": True, "ref": False}
SETS = {
    "fey_season": dict(_day, name="Время года", items=SEASONS),
    "beast_soul": dict(_day, name="Звериная душа", items=BEAST_SOUL),
    "cosmic_omen": dict(_day, name="Космическое знамение", items=OMEN, rest=True),
    "fiend_resist": dict(_day, name="Устойчивость исчадия", items=FIEND),
    "planar_adapt": dict(_day, name="Планарная адаптация", items=PLANAR),
    # заклинания, которые вкладывают после отдыха; known — можно и те, что герой уже знает
    "seance_spell": dict(_day, name="Спиритический сеанс", type="spell", level="max", school=["Прорицание", "Некромантия"], cast=["slot"], rest=True),
    "card_spell": dict(_day, name="Туз в рукаве", type="spell", level="max", known=True, cast=[{"res": "ace_card", "n": 1, "note": "карта, бонусным действием", "econ": "bonus"}], rest=True),
    "stored_spell": dict(_day, name="Хранилище заклинаний", type="spell", level=[1, 2], known=True, classes=["artificer"], cast=[{"res": "spell_storing", "n": 1, "note": "из предмета"}],
                         rest=True),
    "scribe_scroll": dict(_day, name="Свиток мастера скриптория", type="spell", level=[1, 2], classes=["wizard"], book=True,
                          cast=[{"res": "scribe_scroll", "n": 1, "note": "со свитка: как ячейкой на круг выше"}], rest=True),
}

# Экспериментальный эликсир: к6 → что получилось (числа и правила — у умения алхимика, subclasses_data.py)
ELIXIRS = {1: "Лечение", 2: "Стремительность", 3: "Устойчивость", 4: "Смелость", 5: "Полёт", 6: "Трансформация"}
