"""Варианты звуков финалов от ИИ-моделей в лаборатории (animation-lab/fin-candidates.js): сайт отдаёт каждый файл по /lab/."""
import json
import re
from pathlib import Path

from common import client, ok, A  # noqa: F401  (common готовит временную базу до импорта app)

ROOT = Path(__file__).resolve().parent.parent
js = (ROOT / "animation-lab" / "fin-candidates.js").read_text(encoding="utf-8")
ok("new URL('fin-sounds/', document.currentScript.src)" in js, "файлы ищутся рядом со скриптом лаборатории")
cand = json.loads(re.search(r"var CAND = (\{.*?\n  \});", js, re.S).group(1))
ok(len(cand) >= 37, "варианты есть у всех финалов: %d" % len(cand))
files = [f for v in cand.values() for f, _db in v]
ok(all(re.fullmatch(r"fin-[a-z0-9-]+/[a-z0-9]+-\d+", f) for f in files), "имена файлов вида fin-x/moss-1")

# сайт (static/fx-picks.js): у каждого звука, который просят анимации финалов, есть файл, и в лаборатории он — первый вариант
fx = "".join((ROOT / "static" / f).read_text(encoding="utf-8") for f in ("fx-final.js", "fx-finales.js", "fx-finales-3.js", "fx-finales-4.js", "fx-finales-5.js", "fx-finales-6.js"))
picks = (ROOT / "static" / "fx-picks.js").read_text(encoding="utf-8")
site = dict(re.findall(r"'(fin-[a-z0-9-]+)': \['([a-z0-9-]+)', -?[\d.]+, 0, true\]", picks))
asked = {x for call in re.findall(r"c\.sound\(([^;]*)\);", fx) for x in re.findall(r"'(fin-[a-z0-9-]+)'", call)}
if "fin-breath-" in asked:          # дыхание: запись по виду урона, имя составное
    asked = asked - {"fin-breath-"} | {"fin-breath-" + t for t in re.findall(r"(\w+): \['#", re.search(r"var BRE = \{(.*?)\}", fx, re.S).group(1))}
asked |= {"fin-" + x for x in re.findall(r"\bsnd: '([a-z0-9-]+)'", fx)}          # свой звук оружия в таблице финалов: pierce({snd: 'gun'})
ok(len(asked) >= 40 and not asked - set(site), "у каждого финала есть звук-файл: нет " + ", ".join(sorted(asked - set(site))))
ok(set(site) == set(cand), "на сайте и в лаборатории одни и те же финалы")
ok(len(cand["fin-crater"]) == 1, "«Метеориты» выбраны: в лаборатории только играющая запись, остальные — в archive/sounds-old")
for k in ("fin-pixels", "fin-stool", "fin-glass"):
    ok(len([1 for f, _db in cand[k] if "/eleven-" in f]) == 3, k + ": три варианта ElevenLabs на выбор")

# вкладка «Финалы» (fin-list.js): строка на каждую сцену. Раньше разные сцены прятались под одним названием, и «Укол» играл выстрел
listed = re.findall(r"\['(fin-[a-z0-9-]+)', '([a-z0-9:-]+)', '([^']+)', '([^']+)'", (ROOT / "animation-lab" / "fin-list.js").read_text(encoding="utf-8"))
missing = sorted(x for x in set(site) - {x[0] for x in listed} - {"fin-ko"} if not x.startswith("fin-breath-"))          # ko — оглушение, не добивание; десять дыханий список собирает сам
ok(not missing, "в списке финалов есть строка у каждой сцены: нет " + ", ".join(missing))
ok(len({x[2] for x in listed}) == len(listed), "названия в списке не повторяются")
table = "".join((ROOT / "static" / f).read_text(encoding="utf-8") for f in ("fx-finales.js", "fx-finales-3.js", "fx-finales-4.js", "fx-finales-5.js", "fx-finales-6.js", "fx-finish.js"))
ok(all("'%s'" % x[1] in table or "FINALS.%s = " % x[1] in table for x in listed), "ключи списка есть в таблице финалов")

for page in ("sounds.html", "index.html"):
    ok("fin-candidates.js" in (ROOT / "animation-lab" / page).read_text(encoding="utf-8"), "лаборатория %s подключает варианты" % page)

c = client("lab-master", admin=True)
r = c.get("/lab/fin-candidates.js"); ok(r.status_code == 200, "скрипт вариантов: %s" % r.status_code); r.close()
for f in files:
    r = c.get("/lab/fin-sounds/" + f + ".mp3")
    ok(r.status_code == 200 and r.mimetype == "audio/mpeg" and len(r.get_data()) > 2000, "файл %s отдаётся: %s %s" % (f, r.status_code, r.mimetype))
    r.close()
r = c.get("/lab/fin-sounds/../../app.py"); ok(r.status_code == 404, "за пределы лаборатории не выйти: %s" % r.status_code); r.close()
print("ok: %d вариантов у %d финалов отдаются по /lab/" % (len(files), len(cand)))
print("ALL OK")
