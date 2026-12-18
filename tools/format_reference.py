"""Приводит выгруженные тексты умений к аккуратной разметке.

Тексты в static/*_reference.json выгружены со страниц dnd.su построчно: каждая ссылка,
выделение или ячейка таблицы оказалась на отдельной строке. Скрипт склеивает такие
обрывки обратно в абзацы, убирает лишние пробелы, размечает подзаголовки и собирает
таблицы. Результат — простая разметка, которую понимает rules_text.render:

    обычная строка        — абзац;
    **Заголовок**         — подзаголовок (строка целиком в звёздочках);
    **Заголовок.** Текст  — абзац с заголовком в начале;
    | a | b |             — строка таблицы (первая строка — шапка).

Запуск: python tools/format_reference.py  (перезаписывает JSON на месте). Уже размеченный
текст (с таблицами или звёздочками) скрипт не трогает, поэтому повторный запуск безопасен.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tools.reference_tables import TABLES  # noqa: E402  таблицы, собранные вручную

KEY = re.compile(r"^(?:\d+(?:\s*[-–—]\s*\d+)?\+?|\d+-й|\d+/\d+|[¼½¾⅛]|00)$")
TERMINAL = ".!?:…"
CLOSE = ",.;:)!?»…%"
EDITOR_NOTES = ("Explorer's Guide to Wildemount не предоставляет",)   # комментарий редакции сайта, не текст умения
JUNK = {"Сортировка:", "По уровню", "По названию", "Распечатать"}
# Слова, на которых предложение не может закончиться: значит, следующая строка — его продолжение.
CONT = {"и", "или", "в", "во", "на", "с", "со", "к", "ко", "по", "из", "от", "до", "для", "а", "но", "как",
        "при", "о", "об", "у", "за", "под", "над", "без", "через", "либо", "навыком", "навыками", "это", "то"}
PROSE_START = ("Вы ", "Если ", "Когда ", "Каждый ", "Чтобы ", "Пока ", "В ", "На ", "Это ", "Он ", "Она ", "Оно ",
               "Существо ", "Также ", "Кроме ", "После ", "Начиная ", "Как ", "При ")


def looks_heading(line):
    """Строка похожа на подзаголовок: коротко, с большой буквы, без точки и запятых."""
    if not line or len(line) > 70 or line[-1] in TERMINAL + ",;(«-–—=" or line.startswith(("**", "|", "(", "=", "Опциональн")):
        return False
    if not line[0].isupper() or KEY.match(line) or ", " in line or line.startswith(PROSE_START):
        return False
    words = line.split()
    return len(words) <= 9 and words[-1].lower() not in CONT


def short_words(line):
    """Число слов вне скобок: «Холмовая руна (7-й уровень или выше)» — два."""
    bare = re.sub(r"\([^)]*\)", "", line)
    if re.search(r"\d|\b[а-яё]{3,}(?:ет|ют|ит|ят|ется|ются|ится|ятся)\b", bare):
        return 99                       # глагол или число — это предложение, а не название
    return len(bare.split())


def soft(a, b):
    """Разрыв между a и b — артефакт выгрузки, а не конец абзаца."""
    if not a or not b or b.startswith(("|", "**")) or a.startswith(("|", "=")):
        return False
    if b[0] == "=":
        return True
    if b[0] in CLOSE + "(" or a[-1] in "«(" or a.endswith((" -", " –", " —")) or (b[0] == "—" and a[-1] not in TERMINAL):
        return True
    if b[0].islower() or b[0] in "[" or (b[0] == "«" and a[-1] not in TERMINAL and not looks_heading(a)):
        return True
    if a.startswith("Опциональн"):
        return False
    if a[-1] == "," or a.split()[-1].lower() in CONT:
        return True
    # «… совершать» + «Рывок» — ссылка внутри предложения
    if (a[-1].isalpha() and a[-1].islower() or a[-1] in "]»\"") and (b[0].isupper() or b[0] in "«\"" or b[0].isdigit()):
        return (not looks_heading(a) or b[0] == "«") and " = " not in a
    return False


def glue(a, b):
    if b[0] in CLOSE or a[-1] in "«(":
        return a + b
    return a + " " + b


def tidy(s):
    s = s.replace(" ", " ").replace("\t", " ")
    s = re.sub(r" {2,}", " ", s)
    s = re.sub(r" +([,.;:!?)»%…])", r"\1", s)
    s = re.sub(r"([«(]) +", r"\1", s)
    s = re.sub(r"(?<!\.)\.\.(?!\.)", ".", s)          # «..» после склейки, но не многоточие
    s = re.sub(r",(?=[^\s\d»)\]])", ", ", s)
    s = re.sub(r"(?<=[а-яё)»])\.(?=[А-ЯЁ][а-яё])", ". ", s)
    return s.strip()


def table_cell(lines):
    out = lines[0]
    for x in lines[1:]:
        out = glue(out, x)
    return tidy(out).replace("|", "/")


WORD_HEADERS = {("Дракон", "Вид урона"), ("Пушка", "Эффект"), ("Склонность", "Заклинание")}


def parse_word_table(ls, i):
    """Таблица, где ключ первого столбца — слово: «Дракон | Вид урона», «Красный | Огонь»…"""
    if tuple(ls[i:i + 2]) not in WORD_HEADERS:
        return None
    rows, j = [ls[i:i + 2]], i + 2
    while j + 1 < len(ls) and len(ls[j]) <= 25 and ls[j][-1] not in TERMINAL and ls[j][:1].isupper():
        rows.append([ls[j], ls[j + 1]])
        j += 2
    return (rows, j) if len(rows) >= 3 else None


def parse_table(ls, i):
    """Таблица с ключом в первом столбце (уровень, бросок кости), начиная со строки i.

    Шапка — несколько коротких ячеек подряд, затем строки, каждая начинается с ключа.
    -> (rows, end) | None."""
    def header_cell(j):
        if j >= len(ls) or KEY.match(ls[j]) or not (ls[j][:1].isupper() or re.match(r"к\d", ls[j])):
            return None, j
        parts = [ls[j]]
        j += 1
        while j < len(ls) and ls[j][:1].islower() and not KEY.match(ls[j]) and not re.match(r"к\d+$", ls[j]):
            parts.append(ls[j])
            j += 1
        cell = table_cell(parts)
        return (cell, j) if len(cell) <= 45 and (not cell.endswith(".") or cell.endswith("...")) else (None, j)
    if re.search(r"\b[А-ЯЁ]{4,}\b", ls[i]):
        return None                       # заголовок таблицы капсом — не столбец
    head, j = [], i
    while len(head) < 6:
        cell, nj = header_cell(j)
        if not cell:
            break
        head.append(cell)
        j = nj
    if len(head) < 2 or j >= len(ls) or not KEY.match(ls[j]):
        return None
    n = len(head)
    rows = [head]
    if n == 2:
        while j < len(ls) and KEY.match(ls[j]):
            key = ls[j]
            j += 1
            parts = []
            while j < len(ls) and (not parts or not KEY.match(ls[j])):
                if parts:
                    nxt_header = j + 1 < len(ls) and ls[j + 1].startswith("Уровень")
                    title = len(parts) == 1 and parts[0].endswith(".") and len(parts[0]) < 50
                    if nxt_header or (parts[-1].endswith("]") and ls[j][:1].isupper()) or not (soft(parts[-1], ls[j]) or title):
                        break
                    if title:
                        parts[0] = "**" + parts[0] + "**"
                parts.append(ls[j])
                j += 1
            if not parts:
                return None
            rows.append([key, table_cell(parts)])
    else:
        while j + n <= len(ls) and KEY.match(ls[j]):
            cells = ls[j:j + n]
            if any(c.startswith("|") or len(c) > 80 for c in cells):
                break
            rows.append([tidy(c) for c in cells])
            j += n
    if len(rows) < 3:
        return None
    firsts = [int(re.match(r"\d+", r[0]).group()) if re.match(r"\d+", r[0]) else None for r in rows[1:]]
    nums = [x for x in firsts if x is not None]
    if nums != sorted(set(nums)):
        return None                       # ключи не по порядку — значит, шапка определена неверно
    # столбец-ссылка «Список» без содержания убираем
    drop = [c for c in range(n) if all(r[c].lower() == "список" for r in rows[1:])]
    rows = [[x for c, x in enumerate(r) if c not in drop] for r in rows]
    return rows, j


def format_text(text, manual=None):
    """manual: [(первая строка исходной таблицы, [строки разметки], сколько строк исходника заменить)]."""
    if not text or "\n|" in "\n" + text or "**" in text:
        return text
    ls = [tidy(l) for l in text.split("\n")]
    ls = [l for l in ls if l and l not in JUNK]
    cut = next((k for k, l in enumerate(ls) if l.startswith(EDITOR_NOTES)), None)
    ls = ls[:cut]
    for k in range(len(ls) - 1):                       # «Уровень» + «Чародея» — одна ячейка шапки
        if ls[k] == "Уровень" and ls[k + 1] in ("Чародея", "Колдуна", "Жреца", "Друида"):
            ls[k:k + 2] = ["Уровень " + ls[k + 1].lower(), ""]
    ls = [l for l in ls if l]
    out, i = [], 0
    manual = list(manual or [])
    while i < len(ls):
        hit = next((m for m in manual if ls[i] == m[0]), None)
        if hit:
            out.extend(hit[1]); i = len(ls) if hit[2] is None else i + hit[2]; manual.remove(hit); continue
        table = parse_word_table(ls, i) or parse_table(ls, i)
        if table:
            rows, i = table
            out.extend("| " + " | ".join(r) + " |" for r in rows)
            continue
        out.append(ls[i]); i += 1
    if manual:
        raise ValueError(f"Не найдено начало ручной таблицы: {manual[0][0]!r}")
    # склейка обрывков
    res = []
    for line in out:
        if res and not line.startswith("|"):
            prev = res[-1]
            if line == "." and looks_heading(prev) and short_words(prev) <= 6:              # «Заговоры» + «.» — заголовок в начале абзаца
                res[-1] = "**" + prev + ".**"
                continue
            if prev.startswith("**") and prev.endswith(".**"):
                res[-1] = prev + " " + line.lstrip(". ")
                continue
            if soft(prev, line):
                res[-1] = glue(prev, line)
                continue
        res.append(line)
    # подзаголовки
    final, k = [], 0
    while k < len(res):
        line = res[k]
        prev = final[-1] if final else ""
        hard_before = not final or prev[-1:] in TERMINAL or prev.startswith(("|", "**")) or " = " in prev
        nxt = res[k + 1] if k + 1 < len(res) else ""
        k += 1
        if line.startswith("|"):
            final.append(line)
            continue
        if final and hard_before and looks_heading(line) and nxt and not nxt.startswith("**"):
            line = "**" + line + "**"
        elif final and hard_before and line.endswith(".") and len(line) < 60 and looks_heading(line[:-1]) and short_words(line) <= 5 \
                and nxt and not nxt.startswith(("|", "**")) and len(nxt) > 25:
            line = "**" + line + "** " + nxt                   # «Ячейки заклинаний.» + абзац
            k += 1
        final.append(tidy(line))
    return "\n".join(_lists(_optional(final)))


OPT_NOTE = re.compile(r"^(Опциональн(?:ый|ое) (?:вариант [а-я]+(?: [а-я]+){0,2}|умение [а-я]+))\.?\s*(.*)$")
OPT_TAIL = re.compile(r"^\*\*(.+?)\s+(опциональн(?:ый|ое) (?:вариант [а-я ]+|умение [а-я]+))\*\*$")


def _optional(lines):
    """«Опциональный вариант боевого стиля» — пометка к заголовку, а не отдельный абзац."""
    out = []
    for line in lines:
        m = OPT_NOTE.match(line)
        if m and out and out[-1].startswith("**") and out[-1].endswith("**") and not out[-1].endswith(".**"):
            out[-1] = out[-1][:-2] + " (" + m.group(1).lower() + ")**"
            if m.group(2):
                out.append(m.group(2))
            continue
        m = OPT_TAIL.match(line)
        if m:
            line = "**" + m.group(1) + " (" + m.group(2) + ")**"
        out.append(line)
    return out


LIST_TAIL = ("Использовав", "Эффект ", "Эти преимущества", "В качестве альтернативы", "Это умение")  # абзац после списка


def _lists(lines):
    """Короткие пункты после строки с двоеточием — маркированный список."""
    out, k = [], 0
    while k < len(lines):
        line = lines[k]
        out.append(line)
        k += 1
        if not line.endswith(":") or line.startswith("|"):
            continue
        items = []
        while k + len(items) < len(lines):
            x = lines[k + len(items)]
            if x.startswith(("|", "**", "- ") + LIST_TAIL) or len(x) > 160 or re.search(r"[.!?] [А-ЯЁ]", x) or x.endswith(":"):
                break
            items.append(x)
        if len(items) >= 2:
            out.extend("- " + x for x in items)
            k += len(items)
    return out


def format_plain(text):
    """Без разметки (тексты рас, выборов и предысторий показываются и в редакторе как есть):
    только склейка обрывков и пробелы."""
    if not isinstance(text, str) or not text:
        return text
    res = []
    for line in (tidy(l) for l in text.split("\n")):
        if not line:
            continue
        if res and soft(res[-1], line):
            res[-1] = glue(res[-1], line)
        else:
            res.append(line)
    return "\n".join(tidy(x) for x in res)


def _walk_plain(obj):
    if isinstance(obj, str):
        return format_plain(obj)
    if isinstance(obj, list):
        return [_walk_plain(x) for x in obj]
    if isinstance(obj, dict):
        return {k: v if k in ("url", "source_url", "id") else _walk_plain(v) for k, v in obj.items()}
    return obj


def _save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run():
    path = ROOT / "static" / "class_reference.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    for sec in ("classes", "subclasses"):
        for key, rec in data[sec].items():
            rec["text"] = format_text(rec["text"], TABLES.get(f"{sec}/{key}"))
    _save(path, data)
    for name in ("race_reference.json", "option_reference.json", "background_reference.json"):
        path = ROOT / "static" / name
        _save(path, _walk_plain(json.loads(path.read_text(encoding="utf-8"))))


if __name__ == "__main__":
    run()
