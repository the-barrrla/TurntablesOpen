"""Сторож меток выбора: на сайте нет галочек и кружков вида браузера.

Любой input[type=checkbox|radio] рисует static/base.css (блок «Метка выбора»), плашку вокруг него — static/plates.css.
Проверка читает файлы: общий вид на месте, его ничто не отменяет, страницы без base.css рисуют метку сами,
а варианты со своей разметкой берут вид плашки классом plate."""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []


def ok(cond, msg):
    print(("OK   " if cond else "FAIL ") + msg)
    if not cond:
        errors.append(msg)


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def names(*p):
    return sorted(os.path.relpath(x, ROOT).replace("\\", "/") for x in glob.glob(os.path.join(ROOT, *p)))


def css(s):
    return re.sub(r"/\*.*?\*/", "", s, flags=re.S)


def rules(s):
    """(селектор, тело) каждого простого правила, в том числе внутри @media"""
    return [(a.strip(), b) for a, b in re.findall(r"([^{}]+)\{([^{}]*)\}", css(s))]


CHOICE = r"type=\\?[\"']?(?:checkbox|radio)\b"

# 1. общий вид
base = rules(read("static", "base.css"))
mark = [b for a, b in base if a == "input[type=checkbox], input[type=radio]"]
ok(any(re.search(r"(?<![-\w])appearance:\s*none", b) for b in mark), "base.css: у галочки и кружка снят вид браузера")
ok(any(a.startswith("input[type=radio],") and "50%" in b for a, b in base), "base.css: «выбрать один» — круг")
ok(any(":checked" in a and "var(--accent)" in b for a, b in base if a.startswith("input[type=checkbox]")), "base.css: выбранная метка залита акцентом")
ok("--tick-icon:" in read("static", "tokens.css"), "tokens.css: рисунок галочки на месте")
plates = css(read("static", "plates.css"))
ok("label.check" in plates and ".plate" in plates and ":has(> input:checked)" in plates, "plates.css: плашка и её выбранный вид на месте")

# 2. никто не возвращает системный вид
for f in names("static", "*.css") + names("static", "styles", "*.css"):
    bad = [a for a, b in rules(read(f)) if re.search(r"(?<![-\w])appearance:\s*(?:auto|checkbox|radio)", b) or ("accent-color" in b and "range" not in a)]
    ok(not bad, f"{f}: системный вид не возвращается ({'; '.join(bad)[:120]})")
bad = [f for f in names("templates", "*.html") if re.search(r"(?<![-\w])appearance:\s*auto|accent-color", read(f))]
ok(not bad, f"templates: системный вид не возвращается ({', '.join(bad)})")

# 3. рамки и фон полей в стилях оформления не достаются меткам
FIELD = re.compile(r"(?<![-\w.#])input(?![-\w])((?:\[[^\]]*\]|:not\([^)]*\)|:[\w-]+)*)")
for f in names("static", "styles", "*.css"):
    bad = []
    for a, b in rules(read(f)):
        if not re.search(r"(?<![-\w])(?:border|background|box-shadow|outline|border-radius|border-width|border-color)\s*:", b):
            continue
        for m in FIELD.finditer(a):
            t, after = m[1], a[m.end():m.end() + 2].strip()
            if after.startswith(("+", "~")) or "[aria-invalid" in a or re.match(r"\[type=\"?(?!checkbox|radio)", t):
                continue
            if "[type=checkbox]" not in t:
                bad.append(a[:90])
    ok(not bad, f"{f}: правила полей не задевают метки ({'; '.join(bad)[:200]})")

# 4. страницы без общих стилей рисуют метку сами
ok(re.search(r"\.brf-check > input \{[^}]*appearance:\s*none", css(read("static", "print-edit.css"))), "print-edit.css: метка в правке печатного листа своя")
ok(re.search(r":is\(input\[type=checkbox\], input\[type=radio\]\) \{[^}]*appearance:\s*none", read("templates", "ritual_invites.html")), "ritual_invites.html: метка в настройке свитка своя")
OWN = {"character_print.html", "ritual_invites.html"}
for f in names("templates", "*.html"):
    s = read(f)
    if "<html" in s and re.search(CHOICE, s) and "asset('base.css')" not in s:
        ok(os.path.basename(f) in OWN, f"{f}: на странице без base.css метка нарисована (добавьте её вид и имя сюда)")

# 5. варианты со своей разметкой — плашки
OPTS = ("aff-opt", "aff-pick-row", "fear-hero", "cond-opt", "lss-hero", "lss-dif", "ce-camp")
seen = set()
for f in names("templates", "*.html") + names("static", "*.js"):
    for part in read(f).split("<label")[1:]:
        c = re.match(r"[^>]*?class=\\?[\"']([^\"'\\>]*)", part)
        own = [o for o in OPTS if c and re.search(rf"(?<![-\w]){o}(?![-\w])", c[1])]
        if own and re.search(CHOICE, part.split("</label>")[0]):
            seen.update(own)
            ok(re.search(r"(?<![-\w])plate(?![-\w])", c[1]), f"{f}: {own[0]} — плашка (класс plate)")
ok(len(seen) == len(OPTS), f"все варианты со своей разметкой найдены (нет: {', '.join(sorted(set(OPTS) - seen)) or 'нет'})")

print("ALL OK" if not errors else f"FAILED: {len(errors)}")
sys.exit(1 if errors else 0)
