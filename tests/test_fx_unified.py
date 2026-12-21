"""Раздел 23: крит в окне атаки и «оглушён» — по общим правилам анимаций static/fx.js (тайминги, «уменьшить движение»,
звук, ТВ), и сцены облика — вход и «Облик спал» (static/fx-moments.js)."""
import os
import re

from common import ok

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def read(p):
    with open(os.path.join(ROOT, p), encoding="utf-8") as fh:
        return fh.read()


cp, ff, fj, at, live, fm, fmc = (read("static/combat-plus.css"), read("static/fx-final.css"), read("static/fx-final.js"), read("static/attack.js"),
                                 read("static/live.js"), read("static/fx-moments.js"), read("static/fx-moments.css"))
tv, base = read("templates/tv.html"), read("templates/base.html")
common = live.split("COMMON_SOUNDS = new Set", 1)[1].split("]);", 1)[0]

# «оглушён»: оформление — среди стилей эффектов (их подключают сайт, ТВ и лаборатория), свой звук, «уменьшить движение»
ok(".fx-ko-star" not in cp and ".fx-ko-star" in ff and "fx-final.css" in tv and "fx-final.css" in base
   and "fx-final.css" in read("animation-lab/whats-new.html"), "звёздочки «оглушён» — в fx-final.css: сайт, телевизор и лаборатория")
ok("sound: 'ko'" in fj and "FX.TUNES.ko" in fj and "'ko'" in common, "у «оглушён» свой звук, он слушается общих настроек звука стола")
ok(re.search(r"prefers-reduced-motion: reduce\)\s*\{[^}]*\.fx-ko-star \{ display: none; \}", ff) and ".fx-reduced .fx-ko-star { display: none; }" in ff
   and "fx-ko-still" in ff, "«уменьшить движение» (настройка устройства и сайта): без полёта звёзд, слово остаётся")
ok(ff.count("!important") <= 1, "без новых !important")

# крит в окне атаки: свечение — один раз и после сцены «Критическое попадание!»
crit = re.search(r"\.atk-result\.atk-crit \{([^}]*)\}", cp).group(1)
ok("atk-crit-glow 1.6s ease-in-out 1" in crit and ".atk-result.atk-crit.fx-wait { animation: none; }" in cp, "свечение крита — один раз, ждёт конца сцены")
ok(".fx-reduced .atk-result.atk-crit { animation: none; }" in cp, "«уменьшить движение» на сайте выключает и свечение")
ok("classList.add('fx-wait')" in at and "classList.remove('fx-wait')" in at and "FX.onIdle(toAmount)" in at, "окно атаки снимает ожидание, когда сцена доиграла")

# «Облик спал» и вход в облик: одна сцена в двух направлениях, у каждого свой звук
ok("FX.SCENES['shape-revert'] = shapeScene(false)" in fm and "FX.SCENES['shape-enter'] = shapeScene(true)" in fm
   and "T['shape-revert']" in fm and "T['shape-enter']" in fm and "'shape-revert'" in common and "'shape-enter'" in common, "сцены облика со своими звуками")
sh = fmc.split("облик (shape-enter, shape-revert)", 1)[1]
ok(re.search(r"prefers-reduced-motion: reduce\) \{ \.fxsh-bit", sh) and ".fx-reduced .fxsh-bit" in sh, "облик: при «уменьшить движение» без листьев и вспышек — сразу итог")
ok("--sh-wild: color-mix(in srgb, var(--green)" in sh and "--sh-warm: color-mix(in srgb, var(--accent2)" in sh and "var(--bg)" in sh.split("--sh-ink:", 1)[1].split(";", 1)[0],
   "свет и силуэт сцены — от цветов темы (ночь своя, чтобы силуэт читался и в светлых темах)")
ok("    paw: '<g" in fm and "    hero: '<path" in fm and "wolf:" not in fm and "beastOf" not in fm,
   "знак зверя один на всех — след лапы, без силуэтов отдельных зверей (решение Мастера 20.12.2026)")
print("ALL OK")
