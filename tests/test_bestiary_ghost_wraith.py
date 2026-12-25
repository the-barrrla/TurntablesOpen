"""F-125: «Привидение» и «Призрак» в бестиарии были названы наоборот.
По «Бестиарию» (стр. 240–241): «Привидение» (Ghost) — КД 11, хиты 45 (10к8), опасность 4, «Ужасный облик», «Одержимость»,
«Иссушающее касание»; «Призрак» (Wraith) — КД 13, хиты 67 (9к8 + 27), опасность 5, «Вытягивание жизни», «Создание спектра».
Блоки существ были верными — перепутаны были только названия, так что Мастер, ставя «Привидение», получал существо на
ступень опаснее и с другими умениями."""
import os
import sys

from common import *
import seed  # noqa: F401
from turntables import bestiary as B, plan_stock as PS

gm = client("gm", admin=True, create=False)
BOOK = {"ghost": ("Привидение", "Ghost", 11, 45, "10к8", "4", 1100, {"Иссушающее касание", "Эфирность", "Ужасный облик", "Одержимость (перезарядка 6)"}, "привидени", "призрак"),
        "wraith": ("Призрак", "Wraith", 13, 67, "9к8+27", "5", 1800, {"Вытягивание жизни", "Создание спектра"}, "призрак", "привидени")}

for mid, (name, en, ac, hp, hd, cr, xp, acts, own, other) in BOOK.items():
    m = B.SRD_BY_ID[mid]
    ok((m["name"], m["en"]) == (name, en), f"{en}: в бестиарии это «{name}»: {m['name']}")
    ok((m["ac"], m["hp"], m["hd"].replace(" ", ""), m["cr"], m["xp"]) == (ac, hp, hd, cr, xp), f"«{name}»: КД {ac}, хиты {hp} ({hd}), опасность {cr} — как в книге")
    ok({a["n"] for a in m["actions"]} == acts, f"«{name}»: действия те же, что в книге: {sorted(a['n'] for a in m['actions'])}")
    body = " ".join(t["d"] for t in m["traits"] + m["actions"]).lower()
    ok(own in body and other not in body, f"«{name}»: текст блока называет существо так же, как заголовок")
    html = gm.get(f"/bestiary/m/srd:{mid}").get_data(as_text=True)
    ok(f'<h2 class="sb-name">{name}</h2>' in html and all(a.split(" (")[0] in html for a in acts), f"карточка «{name}» на сайте: название и действия на месте")
ok(sum(m["name"] in ("Привидение", "Призрак") for m in B.SRD) == 2, "оба названия встречаются по одному разу")

# наборы существ для планов: дух, привязанный к месту (дом, тюрьма, жилой замок), — «Привидение»; в руинах и на корабле-призраке — оба
for theme, want in (("house", {"ghost"}), ("prison", {"ghost"}), ("castle", {"ghost"}), ("ghostship", {"ghost", "wraith"}), ("castleruin", {"ghost", "wraith"})):
    pool = {m["ref"]: m["name"] for m in PS.pool(theme)}
    got = {r.split(":")[-1] for r in pool if r.split(":")[-1] in BOOK}
    ok(got == want and all(pool[f"srd:{k}"] == BOOK[k][0] for k in got), f"набор «{theme}»: {sorted(pool[f'srd:{k}'] for k in got)}")

# сборщик бестиария берёт названия отсюда: при пересборке они не должны перепутаться снова
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
from monster_names import MONSTERS  # noqa: E402

ok(MONSTERS["ghost"] == "Привидение" and MONSTERS["wraith"] == "Призрак", "названия для пересборки бестиария — те же")
print("ALL OK")
