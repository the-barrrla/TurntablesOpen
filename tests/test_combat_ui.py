"""Визуал и UX боя: статические проверки стилей, иконок и разметки раздела 23 — без базы и сервера."""
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
read = lambda p: (ROOT / p).read_text(encoding="utf-8")  # noqa: E731


def ok(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print("  ✓", msg)


def _rgb(h):
    return [int(h.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]


def _lum(h):
    c = [v / 255 for v in _rgb(h)]
    c = [v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4 for v in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


def _mix(a, b, p):
    return "#" + "".join(f"{round(x * p + y * (1 - p)):02x}" for x, y in zip(_rgb(a), _rgb(b)))


def _cr(a, b):
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + .05) / (lo + .05)


css, cp = read("static/tokens.css") + read("static/base.css") + read("static/components.css") + read("static/screens.css"), read("static/combat-plus.css")

# ---------- 1. цвета — только токены ----------
ok(not re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(", cp), "в combat-plus.css нет жёстких цветов — только токены тем")
ok("--fx-c:#" not in read("static/fx-final.js").split("FX.CARDS.ko", 1)[1].split("};", 1)[0], "анимация «оглушён» — цвет из токена")
gold = re.search(r"--gold: (#[0-9a-f]{6});", css)
pct = re.search(r"--gold-text: color-mix\(in srgb, var\(--gold\) (\d+)%, var\(--text\)\);", css)
ok(gold and pct and "--on-gold:" in css and "--warn-soft:" in css and "--warn-line:" in css, "токены --gold, --gold-text, --on-gold, --warn-soft, --warn-line")
on_gold = re.search(r"--on-gold: (#[0-9a-f]{6});", css).group(1)
ok(_cr(on_gold, gold.group(1)) >= 4.5, "текст на золотой заливке (кнопка «Всё равно записать») ≥ 4.5:1")
crit = re.search(r"\.atk-result\.atk-crit \{([^}]*)\}", cp).group(1)
tint = max(int(x) for x in re.findall(r"var\(--gold\) (\d+)%, transparent", crit.split("box-shadow")[0])) / 100
bad, n = [], 0
for sid, tid, body in re.findall(r'\[data-style="([a-z]+)"\]:is\(\[data-theme="([a-z0-9]+)"\][^{]*\{([^}]*)\}', css):   # темы стилей
    v = dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})\b", body))
    n += 1
    gt = _mix(gold.group(1), v["text"], int(pct.group(1)) / 100)
    crit_bg = _mix(gold.group(1), v["panel"], tint)
    if min(_cr(gt, v["panel"]), _cr(gt, v["bg"]), _cr(gt, crit_bg)) < 4.5 or _cr(v["text"], _mix(gold.group(1), v["panel"], .18)) < 4.5:
        bad.append(f"{sid}/{tid}")
ok(n == 74 and not bad, "золотой текст ≥ 4.5:1 на панели, фоне и плашке крита во всех 74 темах стилей; текст на жёлтой плашке — тоже" + (f" (не проходят: {bad})" if bad else ""))
for sel in (".atk-result.atk-crit .atk-verdict", ".btn.btn-warn", ".rule-warn.warn"):
    rule = re.search(re.escape(sel) + r" \{([^}]*)\}", cp)
    ok(rule and "var(--" in rule.group(1), f"{sel} — на токенах")

# ---------- 2. иконки — из icons.svg, без эмодзи-картинок ----------
svg = read("static/icons.svg")
have = set(re.findall(r'<symbol[^>]* id="([\w-]+)"', svg))
UI23 = ["templates/action.html", "templates/_combat.html", "templates/_party_chase.html", "templates/_scene_secrets.html", "templates/_group_saves.html",
        "templates/_rolls_panel.html", "templates/_rolls_live.html", "templates/_wild_magic.html", "templates/_inventory.html", "templates/character_view.html",
        "templates/shape.html", "templates/rest.html", "templates/xp_give.html", "templates/spell_numbers.html", "templates/_spell_numbers_form.html",
        "templates/npc_view.html", "static/attack.js", "static/damage.js", "static/turn-panel.js", "static/roll-extras.js", "static/combat-setup.js"]
PICTO = re.compile("[🌀-🫿ℹ⏰-⏺☀-⛿✉✔✖]")
found = {f: sorted(set(PICTO.findall(read(f))) - set("★☆" if f.endswith(".html") else "★☆⚡")) for f in UI23}   # ★ — «свои» в бестиарии; ⚡ — только в комментариях скриптов
found = {f: v for f, v in found.items() if v}
ok(not found, "в интерфейсе раздела 23 нет эмодзи-картинок (🏃 🔧 ⚠ ✉ 🔥 🌀 🎲 🍀 💫 ⏳ ⏱) — только иконки; ✓ ✗ ▲ ▼ ★ — текстовые знаки" + (f" (есть: {found})" if found else ""))
used = set()
for f in UI23 + ["static/live.js", "templates/_tv_body.html", "templates/_tracker.html"]:
    used |= set(re.findall(r"(?:icon|ic)\(\s*'(u-[\w-]+)'", read(f)))
ok(used and used <= have, "все значки, что зовут шаблоны и скрипты боя, есть в icons.svg" + (f" (нет: {sorted(used - have)})" if used - have else ""))
for k in ("u-run", "u-wrench", "u-swirl", "u-clover", "u-flame", "u-ko", "u-info", "u-timer"):
    sym = re.search(r'<symbol([^>]*) id="' + k + r'" viewBox="0 0 24 24">', svg)
    ok(sym and 'stroke-width="2"' in sym.group(1), f"{k}: 24×24, обводка 2 px, как у остальных")

print("ALL OK")
