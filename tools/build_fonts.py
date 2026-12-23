"""Собирает файлы шрифтов сайта из уже лежащих в static/fonts описаний @font-face.

Запуск: python tools/build_fonts.py

Что делает:
- fam-<семейство>.css — по файлу на семейство (подгружается, когда человек выбрал шрифт не из своего стиля);
- all.css — все семейства сразу (образцы на странице «Оформление» и стили печатного листа);
- style-<стиль>.css — семейства стиля: те, что уже были в файле, плюс те, что нужны наборам стиля из static/tokens.css;
- families.json — список семейств: имя, вид, запасные шрифты и стили, которым семейство «своё».

Новых шрифтов не скачивает: работает с тем, что есть. Повторный запуск ничего не меняет.
"""
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(ROOT, "static", "fonts")

# вид семейства и запасные шрифты; порядок видов — порядок групп в выборе
KINDS = (("serif", "С засечками"), ("sans", "Без засечек"), ("display", "Заголовочные"), ("hand", "Рукописные"), ("mono", "Моноширинные"))
SERIF, SANS, HAND, MONO = "Georgia, serif", "system-ui, sans-serif", "cursive", "ui-monospace, monospace"
FAMILY_KIND = {
    "Alegreya": ("serif", SERIF), "IBM Plex Serif": ("serif", SERIF), "Kurale": ("serif", SERIF), "Ledger": ("serif", SERIF),
    "Literata": ("serif", SERIF), "Lora": ("serif", SERIF), "Old Standard TT": ("serif", SERIF), "Oranienbaum": ("serif", SERIF),
    "PT Serif": ("serif", SERIF), "Playfair Display": ("serif", SERIF), "Podkova": ("serif", SERIF), "Prata": ("serif", SERIF),
    "Source Serif 4": ("serif", SERIF), "Spectral": ("serif", SERIF),
    "Alegreya Sans": ("sans", SANS), "Comfortaa": ("sans", SANS), "Exo 2": ("sans", SANS), "Fira Sans": ("sans", SANS),
    "Geist": ("sans", SANS), "Golos Text": ("sans", SANS), "IBM Plex Sans": ("sans", SANS), "Inter": ("sans", SANS),
    "Jura": ("sans", SANS), "Manrope": ("sans", SANS), "Montserrat": ("sans", SANS), "Nunito": ("sans", SANS),
    "Nunito Sans": ("sans", SANS), "Onest": ("sans", SANS), "PT Sans": ("sans", SANS), "Philosopher": ("sans", SANS),
    "Roboto Condensed": ("sans", SANS), "Rubik": ("sans", SANS),
    "Cormorant SC": ("display", SERIF), "Cormorant Unicase": ("display", SERIF), "Forum": ("display", SERIF),
    "Ruslan Display": ("display", SERIF), "Yeseva One": ("display", SERIF), "Rubik Mono One": ("display", SANS),
    "Russo One": ("display", SANS), "Tektur": ("display", SANS), "Tiny5": ("display", SANS), "Unbounded": ("display", SANS),
    "Underdog": ("display", SANS),
    "Amatic SC": ("hand", HAND), "Caveat": ("hand", HAND),
    "Fira Code": ("mono", MONO), "Geist Mono": ("mono", MONO), "IBM Plex Mono": ("mono", MONO), "JetBrains Mono": ("mono", MONO),
    "PT Mono": ("mono", MONO),
}
# шрифты самого устройства: файлов нет, годятся в любом стиле
SYSTEM = [{"id": "sysserif", "name": "Системный с засечками", "kind": "serif", "css": "var(--font-serif)", "styles": [], "file": False},
          {"id": "syssans", "name": "Системный без засечек", "kind": "sans", "css": "var(--font-sans)", "styles": [], "file": False}]

FACE = re.compile(r"(?:/\*[^*]*\*/\s*)?@font-face\s*\{[^}]*\}")
NAME = re.compile(r"font-family:\s*'([^']+)'")


def slug(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path, text):
    old = read(path) if os.path.exists(path) else None
    if old != text:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    return old != text


def main():
    faces, order_in_style = {}, {}
    sources = sorted(glob.glob(os.path.join(FONTS, "style-*.css"))) + sorted(glob.glob(os.path.join(FONTS, "fam-*.css")))
    for path in sources:
        sid = os.path.basename(path)[6:-4] if os.path.basename(path).startswith("style-") else None
        for block in FACE.findall(read(path)):
            fam = NAME.search(block).group(1)
            line = " ".join(block.split())
            faces.setdefault(fam, [])
            if line not in faces[fam]:
                faces[fam].append(line)
            if sid and fam not in order_in_style.setdefault(sid, []):
                order_in_style[sid].append(fam)
    unknown = sorted(set(faces) - set(FAMILY_KIND))
    assert not unknown, "нет вида у семейств: %s" % unknown

    # семейства, которые нужны наборам стиля из tokens.css
    tokens = read(os.path.join(ROOT, "static", "tokens.css"))
    for sid, body in re.findall(r'\[data-style="([a-z]+)"\]\[data-font="[a-z0-9]+"\]\s*\{([^}]*)\}', tokens):
        for fam in re.findall(r"--font-(?:head|ui|body|num):\s*'([^']+)'", body):
            assert fam in faces, "набор стиля %s просит семейство без файлов: %s" % (sid, fam)
            if fam not in order_in_style.setdefault(sid, []):
                order_in_style[sid].append(fam)

    changed = []
    for fam, lines in faces.items():
        head = "/* Семейство «%s»: локальная копия Google Fonts, лицензия OFL — рядом. Собрано tools/build_fonts.py. */\n" % fam
        if write(os.path.join(FONTS, "fam-%s.css" % slug(fam)), head + "\n".join(lines) + "\n"):
            changed.append("fam-%s.css" % slug(fam))
    head = "/* Все семейства сайта — для образцов на странице «Оформление» и для стилей печатного листа. Собрано tools/build_fonts.py. */\n"
    if write(os.path.join(FONTS, "all.css"), head + "\n".join(l for fam in sorted(faces) for l in faces[fam]) + "\n"):
        changed.append("all.css")
    for sid, fams in sorted(order_in_style.items()):
        head = ("/* Шрифты стиля «%s»: локальные копии Google Fonts, woff2, кириллица и латиница, 400–700.\n"
                "   Подключается только для выбранного стиля (templates/base.html → fonts/style-<стиль>.css); лицензии — рядом, <семейство>-OFL.txt.\n"
                "   Собрано tools/build_fonts.py по наборам стиля из static/tokens.css. */\n" % sid)
        if write(os.path.join(FONTS, "style-%s.css" % sid), head + "\n".join(l for fam in fams for l in faces[fam]) + "\n"):
            changed.append("style-%s.css" % sid)

    families = [{"id": slug(fam), "name": fam, "kind": FAMILY_KIND[fam][0], "css": "'%s', %s" % (fam, FAMILY_KIND[fam][1]),
                 "styles": sorted(sid for sid, fams in order_in_style.items() if fam in fams), "file": True}
                for fam in sorted(faces, key=str.lower)] + SYSTEM
    data = {"kinds": [list(k) for k in KINDS], "families": families}
    if write(os.path.join(FONTS, "families.json"), json.dumps(data, ensure_ascii=False, indent=1) + "\n"):
        changed.append("families.json")
    print("семейств: %d, стилей: %d, изменено файлов: %d" % (len(faces), len(order_in_style), len(changed)))
    for name in changed:
        print("  " + name)


if __name__ == "__main__":
    main()
