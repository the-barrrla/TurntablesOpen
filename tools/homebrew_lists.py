"""Списки архетипов homebrew: docs/reports/homebrew-archetypes/LIST.md (что есть на dnd.su и что уже на сайте) и MISSING.md (чего не
хватает движку). Источник — sources.json рядом и сами архетипы (turntables/homebrew_archetypes).

    python tools/homebrew_lists.py
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from turntables import class_options as CO  # noqa: E402
from turntables import dnd_data as D  # noqa: E402
from turntables import homebrew_archetypes as HA  # noqa: E402
from turntables import speeds  # noqa: E402
from turntables import subclasses_data as S  # noqa: E402

DOCS = os.path.join(ROOT, "docs", "reports", "homebrew-archetypes")
WHY = {"ua": "Unearthed Arcana — пробные материалы самой Wizards, а не homebrew", "ps": "Plane Shift — выпуски самой Wizards, а не homebrew",
       "extra": "не архетип: набор вариантов к умению класса"}

# Умения без своей механики. Каждое обязано стоять в одном из двух списков или иметь пометку miss: иначе «сайт умеет» — неправда.
INSIDE = {          # считает другое умение: класс/архетип → {умение: где}
    "artificer/forge_master": {"Дополнительная атака": "число атак в «Моём ходе»"},
    "artificer/creation_master": {"Дополнительная атака": "число атак в «Моём ходе»"},
    "artificer/elemental_conduit": {"Дополнительная атака": "число атак в «Моём ходе»"},
    "druid/symbiosis": {"Дополнительная атака": "число атак в «Моём ходе»"},
    "barbarian/primordial_spirit": {"Разделённая ярость": "«Первобытный спутник»: ярость героя действует и на него"},
    "barbarian/extreme_explorer": {"Обусловленная выносливость": "«Прилив адреналина»: Кость Хитов не тратится"},
    "bard/adventurers": {"Мастер импровизации": "смена таланта в окне отдыха"},
    "bard/road": {"Усовершенствованные трюки": "трюки дорог растут с уровнем"},
    "cleric/inquisition": {"Божественная защита": "облик канала с 17 уровня"},
    "cleric/aspiration": {"Апофеоз тени": "канал с 17 уровня"},
    "cleric/elements_domain": {"Божественный канал: первичное могущество": "у каждой стихии своя кнопка"},
    "cleric/night_domain": {"Улучшенный оберег": "оберег с 6 уровня защищает и других"},
    "cleric/community": {"Воплощение народа": "канал с 17 уровня"},
    "druid/warforged_circle": {"Облики круга": "предел «Дикого облика»", "Сконструированное совершенство": "«Стальная кожа» с 14 уровня: иммунитеты"},
    "druid/mutation": {"Облики круга": "предел «Дикого облика»"},
    "fighter/renegade": {"Подходящее оружие для этой работы": "смена улучшений в окне отдыха"},
    "fighter/living_crucible": {"Живой котелок": "счётчик смесей", "Живой катализатор": "смена смеси в окне отдыха"},
    "fighter/clanker": {"Оружие легиона": "счётчик «Ваятеля металла»: 6 вместо 3"},
    "fighter/griffon_knight": {"Превосходное мастерство воздушного боя": "«Мастерство воздушного боя» с 18 уровня"},
    "monk/living_weapon": {"Изменчивый удар": "список «Вид урона» в окне"},
    "ranger/plant_master": {"Жуткие удары": "атака «Удар шипами»: преимущество с 11 уровня"},
    "ranger/green_reaper": {"Разнообразие раздражителей": "«Отравленный удар»: вид урона на выбор"},
    "ranger/vampire_slayer": {"Избранный враг: нежить": "выбор избранного врага"},
    "ranger/zobeck_scout": {"Быстрая детонация": "приспособления бонусным действием"},
    "rogue/fixer": {"Связи": "«Знание улиц»: число удвоено с 9 уровня"},
    "sorcerer/mazeborn": {"Чародейский рывок": "Рывок в окне: «Тратит: бонусное»"},
    "warlock/great_machine": {"Воззвания механизма": "общий список воззваний"},
    "warlock/genie_lord": {"Воззвание гениев": "общий список воззваний"},
    "wizard/geomancer": {"Адепт лей-линий": "проверка лей-силы: мастерство с 10 уровня"},
}
PLAIN = {           # правило без чисел: играется словами
    "artificer/creation_master": {"Эксперт протезирования"}, "bard/adventurers": {"Стратег"}, "cleric/travel": {"Первопроходец"},
    "fighter/gunslinger": {"Молниеносная перезарядка"}, "ranger/zobeck_scout": {"Рыночное чутьё"}, "rogue/fixer": {"Проныра"},
    "sorcerer/blight_marked": {"Гниение"}, "warlock/great_machine": {"Предмет договора"}, "warlock/light_eater": {"Теневой предмет договора"},
    "wizard/doom_croaker": {"Знаток прорицания"}, "wizard/necrophage": {"Знаток Некромантии"},
    "wizard/elven_high_magic": {"Привязанная Магия", "Высшая Магия"},
}
TIERS = {"yes": "Считает сайт", "part": "Считает частично", "hint": "Напоминает", "inside": "В другом умении", "plain": "Правило без чисел", "hand": "Вручную"}
NOTES = {"notes", "spell_notes", "spells_note", "lvl"}          # подсказки: сами ничего не считают
IDLE = {"key", "name", "feat", "econ", "note", "area", "need", "need_why", "src", "cost", "until", "rounds", "lvl", "group", "with_", "opts"}


def counts(meta):
    """Делает ли сайт что-то сам: число, трата, метка, бросок, спасбросок, скорость. Кнопка с одной подсказкой — нет."""
    if meta.get("picks") or meta.get("_slots"):
        return True
    for one in CO._fx_list(meta.get("fx")):
        for k, v in one.items():
            if k in ("act", "stance", "react"):
                if any(x not in IDLE and y and not (x == "effect" and y == "none") for a in v for x, y in a.items()):
                    return True
            elif k == "move":
                if any(callable(t) or speeds.from_text(t) or speeds.NO_HARD in t.lower() for t in v):
                    return True
            elif k not in NOTES:
                return True
    return False


def tier(cid, sid, name, meta):
    """Ярус умения для отчёта (TIERS) или "" — механики нет, а почему, нигде не сказано."""
    where = f"{cid}/{sid}"
    if meta.get("fx") or meta.get("picks") or meta.get("_slots"):
        return ("part" if meta.get("miss") else "yes") if counts(meta) else "hint"
    return "hand" if meta.get("miss") else "inside" if name in INSIDE.get(where, ()) else "plain" if name in PLAIN.get(where, ()) else ""


def write(name, lines):
    with open(os.path.join(DOCS, name), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def main():
    rows = json.load(open(os.path.join(DOCS, "sources.json"), encoding="utf-8"))
    site = {s["url"].split("#")[1]: (cid, s) for cid, subs in S.SUBCLASSES.items() for s in subs if s.get("hb")}
    hb = [r for r in rows if r["kind"] == "hb"]
    done = [r for r in hb if r["anchor"].split("#")[-1] in site]
    out = ["# Архетипы homebrew на dnd.su", "", f"Источник — разделы «Homebrew» на страницах классов dnd.su. Всего {len(hb)}, на сайте {len(done)}.", ""]
    miss = ["# Чего не хватает сайту для архетипов homebrew", "", "Умение здесь уже есть на сайте с полным текстом; строка говорит, что сайт ещё не делает сам.", ""]
    for cid, page in HA.PAGES.items():
        mine = [r for r in hb if r["cls"] == cid]
        ready = sum(r["anchor"].split("#")[-1] in site for r in mine)
        out += [f"## {D.CLASSES_BY_ID[cid]['name']}: {ready} из {len(mine)}", "", "| Архетип | Книга | Уровни умений | На сайте |", "|---|---|---|---|"]
        for r in mine:
            anchor = r["anchor"].split("#")[-1]
            sub = site.get(anchor, (0, None))[1]
            lv = [f[0] for f in sub["features"]] if sub else r["levels"]
            name = sub["name"] if sub else r["name"]
            out.append(f"| [{name}](https://dnd.su/class/{page}/#{anchor}) | {r['book_name']} | {', '.join(map(str, lv)) or '—'} | {'да' if sub else 'ещё нет'} |")
        out.append("")
        lines = [f"- **{s['name']}**, {f[0]} ур., «{f[1]}»: {f[3]['miss']}" for s in S.SUBCLASSES[cid] if s.get("hb") for f in s["features"] if f[3].get("miss")]
        if lines:
            miss += [f"## {D.CLASSES_BY_ID[cid]['name']}", "", *lines, ""]
    out += ["## Не добавляем", ""]
    for kind, why in WHY.items():
        mine = [r for r in rows if r["kind"] == kind]
        out += [f"**{why}** ({len(mine)}):", ""] + [f"- {D.CLASSES_BY_ID[r['cls']]['name']}: {r['name']}" for r in mine] + [""]
    write("LIST.md", out)
    write("MISSING.md", miss)
    print(f"LIST.md: {len(done)} из {len(hb)}; MISSING.md: {sum(x.startswith('- ') for x in miss)} строк")


if __name__ == "__main__":
    main()
