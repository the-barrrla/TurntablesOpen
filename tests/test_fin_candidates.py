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
