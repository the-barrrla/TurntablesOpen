"""Долгий отдых при 0 хитов (Книга игрока, «Отдых»): преимущества — только если в начале отдыха есть хотя бы 1 хит.
Стабилизированный за восемь часов приходит в себя с 1 хитом, но хиты, ячейки, ресурсы и истощение не восстанавливаются;
при смерти — отдых ничего не меняет, журнал просит сначала стабилизировать. С 1 хитом — обычный отдых."""
from common import *  # noqa: F401,F403
from turntables import tracker as T


def state(**kw):
    return T.normalize(kw)


ctx = T.Ctx("Герой", hp_max=20, level=4, presets=[("ki", "Ци", 4, "short")])

# стабилизирован: 1 хит, остальное — как было
st = state(hp=0, death={"s": 3, "f": 0}, exhaustion=2, hd_used=3, slots_used={"1": 2},
           conditions=[{"key": "unconscious", "rounds": None}],
           resources=[{"key": "ki", "name": "Ци", "max": 4, "cur": 0, "reset": "short"}])
ok(len(st["resources"]) == 1, f"ресурс в состоянии: {st['resources']}")
notes = []
T.long_rest(st, ctx, notes)
ok(T.current_hp(st, ctx) == 1, f"стабилизированный приходит в себя с 1 хитом, а не с полными: {st['hp']}")
ok(st["death"] == {"s": 0, "f": 0} and not any(c["key"] == "unconscious" for c in st["conditions"]), "очнулся: без сознания снято")
ok(st["exhaustion"] == 2 and st["hd_used"] == 3 and st["slots_used"] == {"1": 2}, "истощение, кости хитов и ячейки не восстановлены")
ok(st["resources"][0]["cur"] == 0, "ресурсы не восстановлены")
ok(any("0 хитов" in n and "ничего не восстановил" in n for n in notes), f"журнал объясняет: {notes}")

# при смерти: ничего не меняется
st = state(hp=0, death={"s": 1, "f": 1})
notes = []
T.long_rest(st, ctx, notes)
ok(T.current_hp(st, ctx) == 0 and st["death"] == {"s": 1, "f": 1}, "при смерти отдых не поднимает и спасброски не трогает")
ok(any("стабилизируйте" in n for n in notes), f"журнал просит стабилизировать: {notes}")

# с 1 хитом — обычный долгий отдых
st = state(hp=1, exhaustion=1, hd_used=3)
notes = []
T.long_rest(st, ctx, notes)
ok(T.current_hp(st, ctx) == 20 and st["exhaustion"] == 0 and st["hd_used"] == 1, "с 1 хитом — полные хиты, истощение −1, кости хитов")
print("ALL OK")
