"""Отображение текстов правил: абзацы, подзаголовки, списки, таблицы и выделение игровых значений.

Разметка (её готовит tools/format_reference.py):
    обычная строка        — абзац;
    **Заголовок**         — подзаголовок (строка целиком в звёздочках);
    **Заголовок.** Текст  — жирное начало абзаца;
    - пункт               — пункт списка;
    | a | b |             — строка таблицы (первая строка — шапка).
Тексты без разметки (расы, черты, выборы) показываются абзацами по строкам.

Ссылки на справочник (turntables/ref_links.py): render(text, links=Linker) — в абзацах, пунктах и ячейках таблиц,
не в подзаголовках, жирных началах абзацев и шапке таблицы; в абзаце одно название — одна ссылка.
"""
import re
from markupsafe import Markup, escape

# Игровые значения, которые выделяются жирным: кости, дистанции, длительности, Сл, бонусы,
# тип действия, отдых, уровни получения и преимущество/помеха.
_NUM = r"(?:(?<![\d,])\d+(?:,\d+)?|\b(?:одн[аоуий]+|дв[ауе]х?|тр[иеё]х?|четыр[еёх]+|пят[ьи]|десят[ьи]))"
GAME = re.compile("|".join([
    r"(?<![А-Яа-яЁё])\d*к\d+(?:\s*[+−]\s*\d+(?!\s*фут))?",           # 1к8, к20, 2к6 + 3
    r"(?:(?<=\s)|(?<=^)|(?<=\())[+−]\d+\b(?![-–]|\s*фут)",          # +2, −1
    r"(?<![\d,])\d+(?:,\d+)?(?:[-–]\d+)?(?:-| )фут(?:ов(?:ый|ая|ое|ом|ой|ую|ого|ых)?|а|)\b",  # 30 футов, 15-футовом
    r"(?<![\d,])\d+(?:,\d+)? мил[иьяю]\b",
    _NUM + r" (?:минут[уы]?|час(?:а|ов)?|раунд(?:а|ов)?|секунд[уы]?|дн(?:я|ей)|день|сут(?:ки|ок))\b",
    r"Сл(?: спасброска)? \d+",
    r"\d+ \+ (?:ваш )?бонус мастерства(?: \+ (?:ваш )?модификатор \w+)?",
    r"КД \d+|\d+ к КД",
    _NUM + r" (?:временн\w+ )?хит(?:ов|а)?\b",
    r"бонусн\w+ действи\w+",
    r"\bреакци(?:ей|ю)\b",
    r"\bдействием\b",
    r"(?:коротк\w+ или )?продолжительн\w+ отдых\w*|коротк\w+ отдых\w*",
    r"(?:[Оо]дин|два|три|четыре|пять|\d+) раз(?:а)? (?:в|за) (?:ход|раунд|день|сутки)",
    r"с (?:преимуществом|помехой)",
    r"спасброс(?:ок|ка|ке|ком|ки) (?:Силы|Ловкости|Телосложения|Интеллекта|Мудрости|Харизмы)",
    r"\d+-(?:го|м|й|му) уровн(?:я|е|ю)\b",
]))
_EN = re.compile(r"\[([A-Za-z][^\]\n]{0,60})\]")      # английское название в квадратных скобках
_BOLD = re.compile(r"\*\*(.+?)\*\*")


def _inline(text, auto=True, links=None):
    """Экранирует строку и размечает **жирное**, англ. названия, игровые значения и ссылки на справочник."""
    out, pos = [], 0
    for m in _BOLD.finditer(text):
        out.append(_linked(text[pos:m.start()], auto, links))
        out.append(Markup("<b>%s</b>") % m.group(1))
        pos = m.end()
    out.append(_linked(text[pos:], auto, links))
    return Markup("").join(out)


def _linked(text, auto, links):
    if links is None:
        return _plain_inline(text, auto)
    return Markup("").join(links.anchor(t, _plain_inline(part, auto)) if t else _plain_inline(part, auto)
                           for part, t in links.segments(text))


def _plain_inline(text, auto):
    s = str(escape(text))
    if auto:
        s = GAME.sub(lambda m: "<b>" + m.group(0) + "</b>", s)
    s = _EN.sub(r'<span class="rt-en">[\1]</span>', s)
    return Markup(s)


def _table(rows, links=None):
    cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
    head, body = cells[0], cells[1:]
    html = ['<div class="rt-table-wrap"><table class="rt-table"><thead><tr>']
    html += ["<th>%s</th>" % _inline(c, False) for c in head]
    html.append("</tr></thead><tbody>")
    if links is not None:
        links.para()
    for r in body:
        html.append("<tr>" + "".join("<td>%s</td>" % _inline(c, True, links) for c in r) + "</tr>")
    html.append("</tbody></table></div>")
    return "".join(html)


def render(text, links=None):
    """Текст правил → безопасный HTML. links — ref_links.Linker: ссылки на справочник (None — без ссылок)."""
    if not text:
        return Markup("")
    if links is not None:
        links.scope(text)
    lines = [l.strip() for l in str(text).split("\n") if l.strip()]
    html, k = [], 0
    while k < len(lines):
        line = lines[k]
        if line.startswith("|"):
            j = k
            while j < len(lines) and lines[j].startswith("|"):
                j += 1
            html.append(_table(lines[k:j], links))
            k = j
            continue
        if line.startswith("- "):
            j = k
            while j < len(lines) and lines[j].startswith("- "):
                j += 1
            html.append("<ul>" + "".join("<li>%s</li>" % _inline(x[2:], True, links and links.para())
                                         for x in lines[k:j]) + "</ul>")
            k = j
            continue
        if line.startswith("**") and line.endswith("**") and line.count("**") == 2:
            html.append('<p class="rt-h">%s</p>' % escape(line[2:-2]))
        else:
            if links is not None:
                links.para()
            html.append("<p>%s</p>" % _inline(line, True, links))
        k += 1
    return Markup("".join(html))


def line(text, links=None):
    """Одна строка правил без абзаца вокруг — для пункта списка."""
    if links is not None:
        links.scope(text)
        links.para()
    return Markup(_inline(str(text), True, links))


def plain(text):
    """Текст правил без разметки — для подсказок и полей ввода."""
    if not text:
        return text or ""
    out = []
    for line in str(text).split("\n"):
        if line.startswith("|"):
            line = " — ".join(c.strip() for c in line.strip().strip("|").split("|"))
        elif line.startswith("- "):
            line = "• " + line[2:]
        out.append(line.replace("**", ""))
    return "\n".join(out)
