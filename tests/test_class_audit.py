"""Раздел 11: все 13 классов и 118 подклассов сходятся со статьями (эталон tests/class_audit_reference.json).

Таблицы классов на уровнях 1–20, состав умений класса и подклассов, уровни умений подклассов, таблицы заклинаний
подклассов и ссылки на заклинания — без расхождений; спорные случаи разобраны в tools/audit_classes.py.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import audit_classes as AC  # noqa: E402
from turntables import subclasses_data as S  # noqa: E402

assert len(AC.REF) == 13
BOOK = {c: [s for s in subs if not s.get("hb")] for c, subs in S.SUBCLASSES.items()}       # архетипы homebrew — tests/homebrew_util.py
assert sum(len(v["subclasses"]) for v in AC.REF.values()) == sum(len(s) for s in BOOK.values()) == 118

problems = []
for cls in AC.REF:
    problems += [f"{cls}: {x}" for x in AC.table_issues(cls)]
    problems += [f"{cls}: {x}" for x in AC.class_feature_issues(cls)]
    for sub in BOOK[cls]:
        problems += [f"{cls}/{sub['id']}: {x}" for x in AC.subclass_issues(cls, sub)]
problems += [f"нет в справочнике: {x}" for x in AC.missing_spell_refs()]
assert not problems, "\n".join(problems)

# механика умений: каждое ограничение «раз … до отдыха» — ресурс трекера, каждое заклинание из текста умения
# или варианта выдаётся в лист; исключения разобраны с причиной (REVIEWED_HINTS, REVIEWED_OPTIONS)
from turntables import classes_data as C  # noqa: E402
hints = [f"{cls}: {h[2]} — {h[4]}" for cls in AC.REF
         for feats, dom, pre, sub in [(C.FEATURES[cls], "classes", cls, None)] +
         [(s["features"], "subclasses", f"{cls}/{s['id']}", s) for s in BOOK[cls]]
         for h in AC.mechanics_hints(cls, feats, dom, pre, sub)]
assert not hints and not AC.option_hints(), "\n".join(hints + AC.option_hints())

# эталон действительно проверяет числа: ярость 20 уровня, ци, скрытая атака, воззвания и ячейки договора
ref = {c: {r["level"]: r for r in AC.REF[c]["table"]} for c in AC.REF}
assert ref["barbarian"][20]["rages"] == "Неограниченно" and AC.model_row("barbarian", 20)["rages"] == 99
assert ref["monk"][17]["ki"] == "17" and ref["rogue"][11]["sneak_attack"] == "6к6"
assert ref["warlock"][11]["pact_slots"] == "3" and ref["warlock"][18]["invocations"] == "8"
assert AC.REF["druid"]["subclasses"]["land"]["spell_tables"] and AC.REF["cleric"]["subclasses"]["twilight"]["spells"]

# расхождение ловится: подмена числа в модели даёт замечание
row = AC.model_row
AC.model_row = lambda cls, level, sub=None: dict(row(cls, level, sub), ki=0) if cls == "monk" else row(cls, level, sub)
assert any("«ki»" in x for x in AC.table_issues("monk"))
AC.model_row = row

print("ALL OK: 13 классов и 118 подклассов сходятся со статьями")
print("ALL OK")
