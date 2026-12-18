"""Перевод «сырых» размеров шрифта и радиусов на токены.

    python tools/css_tokenize.py static/x.css            — показать, что будет заменено
    python tools/css_tokenize.py static/x.css --write    — заменить в файле
    python tools/css_tokenize.py static/x.css --hover    — заодно обернуть чистые :hover-правила в @media (hover: hover)

Как функция: from css_tokenize import tokenize; text2, log = tokenize(text, want=lambda selector: True).
- font-size: Nrem / font: … Nrem … → var(--fs-*) (ближайшая ступень, мельче .7rem не бывает);
- border-radius: Npx (одно значение) → var(--r-*); 99px/999px/9999px → var(--r-pill);
- правило, где каждый селектор с :hover и которое не внутри @media (hover…) → оборачивается в @media (hover: hover).
Комментарии и всё остальное сохраняются байт в байт; файлы без tokens.css (печать, ритуал) переводить нельзя."""
import re

FS = [(.72, '2xs'), (.8, 'xs'), (.88, 'sm'), (.96, 'md'), (1.04, 'base'), (1.17, 'lg'), (1.37, 'xl'), (1.7, '2xl'), (2.3, '3xl'), (3.0, '4xl')]


def fs_tok(v):
    for lim, name in FS:
        if v <= lim + 1e-9:
            return f'var(--fs-{name})'
    return None


def r_tok(px):
    if px >= 99:
        return 'var(--r-pill)'
    if px <= 3:
        return None
    if px <= 4:
        return 'var(--r-xs)'
    if px <= 6:
        return 'var(--r-sm)'
    if px <= 9:
        return 'var(--r-md)'
    if px <= 13:
        return 'var(--r-lg)'
    if px <= 20:
        return 'var(--r-xl)'
    return None


def size_rem(num, unit):
    """Размер в rem: rem как есть, px — делённый на 16 (корневой размер)."""
    return float(num) / 16 if unit == 'px' else float(num)


def fix_body(body, log, sel):
    def fsrep(m):
        t = fs_tok(size_rem(m.group(2), m.group(3)))
        if not t:
            return m.group(0)
        log.append(f'{sel[:60]}: font-size {m.group(2)}{m.group(3)} → {t}')
        return m.group(1) + t
    body = re.sub(r'(font-size\s*:\s*)(\d*\.?\d+)(rem|px)(?=\s*(;|$|!))', fsrep, body)

    def fontrep(m):
        val = m.group(2)
        mm = re.search(r'(?<![\w.-])(\d*\.?\d+)(rem|px)(?=(/|\s))', val)
        if not mm or 'var(--fs' in val:
            return m.group(0)
        t = fs_tok(size_rem(mm.group(1), mm.group(2)))
        if not t:
            return m.group(0)
        log.append(f'{sel[:60]}: font {mm.group(1)}{mm.group(2)} → {t}')
        return m.group(1) + val[:mm.start()] + t + val[mm.end():]
    body = re.sub(r'((?<![\w-])font\s*:\s*)([^;]+)', fontrep, body)

    def rrep(m):
        val = m.group(2).strip()
        parts = val.split()
        # одно значение или 2–4 значения через пробел (только px и 0); эллипсы «a / b» не трогаем
        if not parts or '/' in val or not all(re.fullmatch(r'0|\d+(?:\.\d+)?px', p) for p in parts):
            return m.group(0)
        new = []
        for p in parts:
            t = r_tok(float(p[:-2])) if p.endswith('px') else None
            if p.endswith('px') and not t:
                return m.group(0)
            new.append(t or p)
        if new == parts:
            return m.group(0)
        log.append(f'{sel[:60]}: radius {val} → {" ".join(new)}')
        return m.group(1) + ' '.join(new) + m.group(3)
    body = re.sub(r'(border-radius\s*:\s*)([^;!]+?)(\s*(?:!important)?\s*(?:;|$))', rrep, body)
    return body


def tokenize(text, want, hover=True):
    """Обходит правила (с вложенностью @media/@supports), правит тела подходящих."""
    log = []
    out = []
    i, n = 0, len(text)
    stack = []          # заголовки открытых @-блоков
    seg = 0
    while i < n:
        if text.startswith('/*', i):
            j = text.find('*/', i + 2)
            i = n if j < 0 else j + 2
            continue
        c = text[i]
        if c == '{':
            head = text[seg:i]
            sel = head.strip()
            if sel.startswith('@'):
                stack.append(sel)
                out.append(text[seg:i + 1])
                i += 1; seg = i
                continue
            j = text.find('}', i)
            body = text[i + 1:j]
            # префикс (до селектора) сохраняем как есть
            selc = re.sub(r'/[*].*?[*]/', '', sel, flags=re.S).strip()
            if want(selc):
                nb = fix_body(body, log, selc)
                parts = [p.strip() for p in selc.split(',')]
                in_hover = any('hover' in h for h in stack)
                if hover and not in_hover and parts and all(':hover' in p for p in parts) and not any(':focus' in p for p in parts):
                    lead = head[:len(head) - len(head.lstrip())]
                    out.append(text[seg:seg + len(lead)])
                    out.append('@media (hover: hover) { ' + sel + ' {' + nb + '} }')
                    log.append(f'{selc[:60]}: hover → @media (hover: hover)')
                    i = j + 1; seg = i
                    continue
                out.append(text[seg:i + 1]); out.append(nb); out.append('}')
            else:
                out.append(text[seg:j + 1])
            i = j + 1; seg = i
            continue
        if c == '}':
            if stack:
                stack.pop()
            out.append(text[seg:i + 1])
            i += 1; seg = i
            continue
        i += 1
    out.append(text[seg:])
    res = ''.join(out)
    return res, log


if __name__ == '__main__':
    import sys
    path = sys.argv[1]
    t = open(path, encoding='utf-8', newline='').read()
    r, lg = tokenize(t, lambda s: True, hover='--hover' in sys.argv)
    print(len(lg), 'замен')
    for line in lg:
        print('  ', line)
    if '--write' in sys.argv and lg:
        open(path, 'w', encoding='utf-8', newline='').write(r)
        print('записано:', path)
