"""Сцена «Порядок ходов»: имя в карточке не режется в одну строку (F-005). Сама вёрстка проверяется в браузере —
tests/browser_turn_order_names.py; здесь — что правило стилей не вернулось к одной строке с многоточием."""
import re

from common import *

css = open(os.path.join(os.path.dirname(os.path.abspath(A.__file__)), "static", "fx-table.css"), encoding="utf-8").read()
name = re.search(r"^\.nxo-name \{(.*?)\}", css, re.S | re.M).group(1)
card = re.search(r"^\.nxo-card \{(.*?)\}", css, re.S | re.M).group(1)
ok("nowrap" not in name and "line-clamp: 2" in name and "overflow-wrap: anywhere" in name, "имя переносится на вторую строку, длинное слово не вылезает из карточки")
ok(re.search(r"@media \(max-width: 480px\) \{ \.nxo-name \{[^}]*line-clamp: 3", css), "на телефоне имени три строки")
ok("grid-template-rows: auto 1fr auto" in card and "align-self: start" in name, "число инициативы прижато к низу карточки: в ряду числа на одной высоте")
print("ALL OK")
