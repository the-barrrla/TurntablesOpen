"""Аудит CSS для дизайн-системы: пересчитывает цифры и показывает,
сколько «сырых» значений ещё не переведено на токены (static/tokens.css).

    python tools/css_audit.py            — сводка по всем файлам static/*.css
    python tools/css_audit.py --files    — плюс построчно по каждому файлу

Считается без блока тем (static/tokens.css и static/styles/*.css — это определения токенов и подписи стилей, их не трогаем).
«Сырое» значение: размер шрифта в rem/px вместо var(--fs-*), радиус в px вместо var(--r-*), цвет #hex/rgb() вне токенов,
запасной цвет у переменной var(--x, #hex), :hover вне @media (hover: hover)."""
import collections
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = {"tokens.css"}   # static/styles/*.css (подписи стилей) — в подпапке, в обход не попадают
G = collections.Counter


def strip_comments(s):
    return re.sub(r"/\*.*?\*/", "", s, flags=re.S)


def rules(text):
    """(селектор, тело, в @media (hover…)?) с учётом вложенных @-блоков."""
    out, stack, i, seg = [], [], 0, 0
    while i < len(text):
        c = text[i]
        if c == "{":
            head = text[seg:i].strip()
            if head.startswith("@"):
                stack.append(head); i += 1; seg = i; continue
            j = text.find("}", i)
            out.append((head, text[i + 1:j], any("hover" in h for h in stack)))
            i = j + 1; seg = i; continue
        if c == "}":
            if stack:
                stack.pop()
            i += 1; seg = i; continue
        i += 1
    return out


def audit(path):
    raw = open(path, encoding="utf-8").read()
    s = strip_comments(raw)
    r = dict(lines=raw.count("\n") + 1, kb=round(len(raw.encode("utf-8")) / 1024))
    r["hex"] = len(re.findall(r"#[0-9a-fA-F]{3,8}\b", s))
    r["rgb"] = len(re.findall(r"\b(?:rgba?|hsla?)\(", s))
    r["fallback"] = len(re.findall(r"var\(--[\w-]+,\s*(?:#|rgb)", s))
    fs = re.findall(r"font-size\s*:\s*([^;}]+)", s)
    r["font_size"] = len(fs)
    r["fs_raw"] = sum(1 for v in fs if re.search(r"\d(?:rem|px)\b", v) and "var(--fs" not in v)
    r["fs_raw"] += len([v for v in re.findall(r"(?<![\w-])font\s*:\s*([^;}]+)", s) if re.search(r"\d(?:rem|px)\b", v) and "var(--fs" not in v])
    rad = re.findall(r"border-radius\s*:\s*([^;}]+)", s)
    r["radius"] = len(rad)
    r["rad_raw"] = sum(1 for v in rad if re.search(r"\b([4-9]|[1-9]\d+)px\b", v) and "var(" not in v)
    r["shadow"] = len(re.findall(r"box-shadow\s*:", s))
    r["z"] = len(re.findall(r"z-index\s*:", s))
    r["media"] = len(re.findall(r"@media", s))
    r["important"] = s.count("!important")
    r["hover_raw"] = sum(1 for sel, body, in_hover in rules(s) if ":hover" in sel and not in_hover
                         and all(":hover" in p for p in sel.split(",")))
    r["tokens"] = len(re.findall(r"var\(--(?:fs|r|sp|elev|z|dur|ease|focus|touch|ring)-?[\w]*", s))
    return r, s


def main():
    files = sorted(f for f in glob.glob(os.path.join(ROOT, "static", "*.css")) if os.path.basename(f) not in SKIP)
    tot, per = G(), {}
    fs_vals, rad_vals, z_vals, mq = G(), G(), G(), G()
    for f in files:
        r, s = audit(f)
        per[os.path.basename(f)] = r
        tot.update(r)
        fs_vals.update(v.strip() for v in re.findall(r"font-size\s*:\s*([^;}]+)", s))
        rad_vals.update(v.strip() for v in re.findall(r"border-radius\s*:\s*([^;}]+)", s))
        z_vals.update(v.strip() for v in re.findall(r"z-index\s*:\s*([^;}]+)", s))
        mq.update(re.sub(r"\s+", " ", m.strip()) for m in re.findall(r"@media\s*([^{]+)\{", s))
    print(f"Файлов: {len(files)}, строк: {tot['lines']}, {tot['kb']} КБ (без tokens.css и static/styles/)")
    print(f"Цвета напрямую: #hex {tot['hex']}, rgb()/hsl() {tot['rgb']}; запасные цвета var(--x, #…): {tot['fallback']}")
    print(f"font-size: {tot['font_size']} объявлений, {len(fs_vals)} разных; не на токенах: {tot['fs_raw']}")
    print(f"border-radius: {tot['radius']} объявлений, {len(rad_vals)} разных; не на токенах: {tot['rad_raw']}")
    print(f"box-shadow: {tot['shadow']}; z-index: {tot['z']} ({len(z_vals)} разных); @media: {tot['media']} ({len(mq)} разных)")
    print(f"!important: {tot['important']}; :hover вне (hover: hover): {tot['hover_raw']}; обращений к токенам шкал: {tot['tokens']}")
    if "--files" in sys.argv:
        cols = ["lines", "hex", "fallback", "fs_raw", "rad_raw", "hover_raw", "important", "tokens"]
        print("\nфайл | " + " | ".join(cols))
        for name, r in sorted(per.items(), key=lambda kv: -(kv[1]["fs_raw"] + kv[1]["rad_raw"])):
            print(f"{name} | " + " | ".join(str(r[c]) for c in cols))


if __name__ == "__main__":
    main()
