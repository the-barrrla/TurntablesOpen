"""Слияние повторов селекторов в CSS без изменения каскада.

    python tools/css_dedupe.py static/style.css            — показать, что будет слито
    python tools/css_dedupe.py static/style.css --write    — слить в файле

Правило B (тот же селектор в том же @-блоке, что у более раннего A) переносится в A, только если между A и B
ни одно правило (с любым селектором, в любом @media) не задаёт свойства из той же «семьи», что у B:
border-* ↔ border, font-* ↔ font, margin-* ↔ margin, top/left/… ↔ inset, gap ↔ row-gap… Тогда для любого элемента
итоговые значения не меняются: у A и B одна специфичность, а промежуточные правила этих свойств не касаются.
Свойства B дописываются в конец A (одноимённые в A заменяются значением из B). Комментарии остаются на месте."""
import re
import sys


def split_decls(body):
    """Объявления тела правила с учётом скобок и строк: [(свойство, полный текст объявления)]."""
    out, depth, cur, q = [], 0, [], None
    for ch in body:
        if q:
            cur.append(ch)
            if ch == q:
                q = None
            continue
        if ch in '"\'':
            q = ch
        elif ch == '(':
            depth += 1
        elif ch == ')':
            depth -= 1
        if ch == ';' and depth == 0:
            out.append(''.join(cur)); cur = []
            continue
        cur.append(ch)
    if ''.join(cur).strip():
        out.append(''.join(cur))
    res = []
    for d in out:
        d2 = re.sub(r'/\*.*?\*/', '', d, flags=re.S).strip()
        if not d2 or ':' not in d2:
            continue
        res.append((d2.split(':', 1)[0].strip().lower(), d2))
    return res


def family(prop):
    if prop.startswith('--'):
        return prop
    if prop in ('top', 'left', 'right', 'bottom', 'inset') or prop.startswith('inset-'):
        return 'inset'
    if prop in ('gap', 'row-gap', 'column-gap', 'grid-gap'):
        return 'gap'
    if prop.startswith(('place-', 'align-', 'justify-')):
        return 'align'
    return prop.split('-')[0]


def parse(text):
    """Плоский список правил: dict(start, end, sel, body_start, body_end, top) — top=True для правил верхнего уровня."""
    rules, stack, i, seg, n = [], [], 0, 0, len(text)
    while i < n:
        if text.startswith('/*', i):
            j = text.find('*/', i + 2); i = n if j < 0 else j + 2
            if not stack or True:
                pass
            continue
        c = text[i]
        if c == '{':
            head = text[seg:i]
            sel = re.sub(r'/\*.*?\*/', '', head, flags=re.S).strip()
            if sel.startswith('@'):
                stack.append(sel); i += 1; seg = i; continue
            j = text.find('}', i)
            lead = len(head) - len(head.lstrip())
            # начало правила — после комментариев, стоящих перед селектором
            m = list(re.finditer(r'/\*.*?\*/', head, flags=re.S))
            start = seg + (m[-1].end() if m else 0)
            start += len(text[start:i]) - len(text[start:i].lstrip())
            rules.append(dict(start=start, end=j + 1, sel=' '.join(sel.split()), body_start=i + 1, body_end=j, top=not stack, ctx=tuple(' '.join(x.split()) for x in stack)))
            i = j + 1; seg = i; continue
        if c == '}':
            if stack:
                stack.pop()
            i += 1; seg = i; continue
        i += 1
    return rules


def same_block(text, a_end, b_start, depth):
    """Между концом A и началом B уровень вложенности @-блоков ни разу не опускается ниже depth."""
    seg = re.sub(r'/\*.*?\*/', '', text[a_end:b_start], flags=re.S)
    level = depth
    for ch in seg:
        if ch == '{':
            level += 1
        elif ch == '}':
            level -= 1
            if level < depth:
                return False
    return level == depth


def dedupe(text):
    log = []
    while True:
        rules = parse(text)
        fams = [{family(p) for p, _ in split_decls(text[r['body_start']:r['body_end']])} for r in rules]
        done = False
        first = {}
        for k, r in enumerate(rules):
            key = (r['ctx'], r['sel'])
            if key not in first:
                first[key] = k
                continue
            a = first[key]
            # A и B должны лежать в одном и том же @-блоке (а не в двух одинаковых): между ними блок не закрывался
            if not same_block(text, rules[a]['end'], r['start'], len(r['ctx'])):
                first[key] = k
                continue
            fb = fams[k]
            if any(fams[m] & fb for m in range(a + 1, k)):
                first[key] = k          # дальше сливаем уже с этим (более поздним) правилом
                continue
            ra = rules[a]
            da = split_decls(text[ra['body_start']:ra['body_end']])
            db = split_decls(text[r['body_start']:r['body_end']])
            props_b = {p for p, _ in db}
            kept = [d for p, d in da if p not in props_b]
            merged = '; '.join(kept + [d for _, d in db])
            new_a = text[ra['start']:ra['body_start']] + ' ' + merged + '; }'
            # убрать B вместе с хвостовым переводом строки
            b_end = r['end']
            if text[b_end:b_end + 2] == '\r\n':
                b_end += 2
            elif text[b_end:b_end + 1] == '\n':
                b_end += 1
            text = text[:ra['start']] + new_a + text[ra['end']:r['start']] + text[b_end:]
            log.append(f'{r["sel"][:70]}: {len(db)} свойств перенесено выше')
            done = True
            break
        if not done:
            return text, log


if __name__ == '__main__':
    path = sys.argv[1]
    t = open(path, encoding='utf-8', newline='').read()
    r, lg = dedupe(t)
    print(len(lg), 'слияний')
    for line in lg:
        print('  ', line)
    if '--write' in sys.argv and lg:
        open(path, 'w', encoding='utf-8', newline='').write(r)
        print('записано:', path)
