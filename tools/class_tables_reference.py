"""Извлекает из локальных статей dnd.su (articles/) эталон для сверки классов: таблицу класса по уровням,
умения класса и подклассов с уровнями, таблицы заклинаний подклассов.

Запуск: python tools/class_tables_reference.py [--articles articles] [--output tests/class_audit_reference.json]
Результат читает tests/test_class_audit.py и tools/audit_classes.py: сами статьи в Git не входят.
Берутся только официальные подклассы (до раздела «Unearthed Arcana & Unofficial»), уровень — из строки
«N-й уровень, умение …» под заголовком умения.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from turntables import subclasses_data as S  # noqa: E402

ARTICLES = {
    "artificer": "0043_137-artificer.txt", "barbarian": "0044_87-barbarian.txt", "bard": "0045_88-bard.txt",
    "cleric": "0046_89-cleric.txt", "druid": "0047_90-druid.txt", "fighter": "0048_91-fighter.txt",
    "monk": "0049_93-monk.txt", "paladin": "0050_94-paladin.txt", "ranger": "0051_97-ranger.txt",
    "rogue": "0052_99-rogue.txt", "sorcerer": "0053_101-sorcerer.txt", "warlock": "0054_104-warlock.txt",
    "wizard": "0055_105-wizard.txt",
}
SLOTS9 = [f"s{i}" for i in range(1, 10)]
SLOTS5 = SLOTS9[:5]
# колонки таблицы класса: до столбца «Умения» и после него
COLUMNS = {
    "artificer": ([], ["infusions_known", "infused_items", "cantrips"] + SLOTS5),
    "barbarian": ([], ["rages", "rage_damage"]),
    "bard": ([], ["cantrips", "known"] + SLOTS9),
    "cleric": ([], ["cantrips"] + SLOTS9),
    "druid": ([], ["cantrips"] + SLOTS9),
    "fighter": ([], []),
    "monk": (["martial_arts", "ki", "unarmored_movement"], []),
    "paladin": ([], SLOTS5),
    "ranger": ([], ["known"] + SLOTS5),
    "rogue": (["sneak_attack"], []),
    "sorcerer": (["sorcery_points"], ["cantrips", "known"] + SLOTS9),
    "warlock": ([], ["cantrips", "known", "pact_slots", "pact_level", "invocations"]),
    "wizard": ([], ["cantrips"] + SLOTS9),
}
VALUE = re.compile(r"^(-|—|[+-]?\d+|\d*к\d+|∞|Неограниченно|\+\d+ футов|\d+-й)$")
LEVEL_LINE = re.compile(r"^(\d+)-й уровень,?\s*(.*)$")


def norm(s):
    return re.sub(r"\s+", " ", s.replace("ё", "е").replace("Ё", "Е")).strip().lower()


def parse_table(lines, cls):
    pre, post = COLUMNS[cls]
    start = next(i for i, x in enumerate(lines) if x == "Уровень" and i > 10)
    i = next(j for j in range(start, len(lines)) if lines[j] == "1" and lines[j + 1] == "+2")
    rows = []
    for level in range(1, 21):
        prof = f"+{2 + (level - 1) // 4}"
        assert lines[i] == str(level) and lines[i + 1] == prof, (cls, level, lines[i:i + 3])
        i += 2
        row = {"level": level}
        for col in pre:
            row[col] = lines[i]
            i += 1
        # ячейка умений: «имя , имя …»; опциональные умения TCE иногда идут следом без запятой (в т. ч. после «-»)
        feats = [] if lines[i] in ("-", "—") else [lines[i]]
        i += 1

        def row_start(j):
            return level < 20 and lines[j] == str(level + 1) and lines[j + 1] == f"+{2 + level // 4}"
        while True:
            if lines[i] == ",":
                feats.append(lines[i + 1])
                i += 2
            elif level < 20 and not row_start(i) and not (post and VALUE.match(lines[i])):
                feats.append(lines[i])
                i += 1
            else:
                break
        row["features"] = feats
        for col in post:
            value = lines[i]
            if value == "Неограниченно" and lines[i + 1] == "∞":
                i += 1
            row[col] = value
            i += 1
        rows.append(row)
    return rows


def headings(lines, lo, hi):
    """Умения с уровнем в диапазоне строк: [(строка, заголовок, уровень, опциональное?, чьё умение)]."""
    out = []
    for i in range(lo, hi - 1):
        m = LEVEL_LINE.match(lines[i + 1])
        if not m or len(lines[i]) > 90:
            continue
        rest = m.group(2)
        k = i + 2
        optional = False
        while not rest.startswith("умение") and k < i + 5:
            if lines[k] == "опциональное":
                optional = True
            else:
                rest = (rest + " " + lines[k]).strip()
            k += 1
        if not rest.startswith("умение"):
            continue
        out.append((i, lines[i], int(m.group(1)), optional, rest[len("умение"):].strip()))
    return out


SPELL_EN = re.compile(r"\[([^\]]+)\]")


def spell_tables(lines, lo, hi):
    """Таблицы заклинаний в разделе: «Уровень … | Заклинания» → [(заголовок, {уровень: [англ. названия]})]."""
    out = []
    i = lo
    while i < hi - 3:
        head = next((j for j in range(i + 1, i + 4) if lines[j].startswith("Заклинани")), None) \
            if lines[i].startswith("Уровень") else None
        if head is None:
            i += 1
            continue
        title = next((lines[k] for k in range(i - 1, max(lo, i - 4) - 1, -1)
                      if not lines[k].startswith("Уровень") and len(lines[k]) < 60), "")
        table, j, cur = {}, head + 1, None
        while j < hi:
            tok = lines[j]
            if re.fullmatch(r"\d+(-й)?|Заговор", tok):
                cur = 0 if tok == "Заговор" else int(tok.rstrip("-й"))
                table.setdefault(cur, [])
            elif cur is not None and SPELL_EN.search(tok):
                table[cur] += [m.strip().lower() for m in SPELL_EN.findall(tok)]
            elif cur is not None and not re.fullmatch(r"[,*\-]+|\([а-я., ]+\),?|\*,?", tok):
                break
            j += 1
        if table:
            out.append((title, {str(k): v for k, v in table.items()}))
        i = j
    return out


def extract(path, cls):
    lines = [x.strip() for x in Path(path).read_text(encoding="utf-8").splitlines()]
    lines = [x for x in lines if x]
    ua = [i for i, x in enumerate(lines) if x == "Unearthed Arcana & Unofficial"]
    end = ua[1] if len(ua) > 1 else len(lines)
    table = parse_table(lines, cls)
    subs = S.SUBCLASSES[cls]
    # начало раздела подкласса: строка с его названием, за которой идёт описание или источник (после таблицы)
    first_feature = next(i for i, *_ in headings(lines, 0, end))
    starts = {}
    for sub in subs:
        names = {norm(sub["name"])}
        hits = [i for i in range(first_feature, end) if norm(lines[i]) in names
                and i + 1 < len(lines) and not LEVEL_LINE.match(lines[i + 1])]
        if hits:
            starts[sub["id"]] = hits[0]
    order = sorted(starts.items(), key=lambda kv: kv[1])
    class_end = order[0][1] if order else end
    result = {"table": table, "features": [], "subclasses": {}}
    heads = headings(lines, 0, class_end)
    for n, (i, name, lvl, opt, owner) in enumerate(heads):
        item = {"name": name, "level": lvl, "optional": opt, "owner": owner}
        if norm(name).startswith("дополнительные заклинания"):
            # расширенный список класса из Tasha: таблица по кругам заклинаний
            stop = heads[n + 1][0] if n + 1 < len(heads) else class_end
            tables = spell_tables(lines, i, stop)
            item["spells"] = tables[0][1] if tables else {}
        result["features"].append(item)
    for n, (sid, lo) in enumerate(order):
        hi = order[n + 1][1] if n + 1 < len(order) else end
        feats = [{"name": name, "level": lvl, "optional": opt, "owner": owner}
                 for _i, name, lvl, opt, owner in headings(lines, lo, hi)]
        tables = spell_tables(lines, lo, hi)
        result["subclasses"][sid] = {"features": feats, "spells": tables[0][1] if tables else None,
                                     "spells_title": tables[0][0] if tables else None,
                                     "spell_tables": tables if len(tables) > 1 else []}
    missing = [s["id"] for s in subs if s["id"] not in starts]
    if missing:
        result["missing_sections"] = missing
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--articles", type=Path, default=ROOT / "articles")
    ap.add_argument("--output", type=Path, default=ROOT / "tests" / "class_audit_reference.json")
    args = ap.parse_args()
    data = {"source": "локальный снимок 5e14.dnd.su (articles/)", "classes": {}}
    for cls, name in ARTICLES.items():
        data["classes"][cls] = extract(args.articles / name, cls)
    args.output.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for cls, d in data["classes"].items():
        print(cls, len(d["features"]), "умений класса,", len(d["subclasses"]), "подклассов",
              "нет разделов: " + ", ".join(d["missing_sections"]) if d.get("missing_sections") else "")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
