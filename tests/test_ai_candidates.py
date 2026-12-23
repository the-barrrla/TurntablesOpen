"""Варианты остальных звуков сайта от ИИ-моделей в лаборатории (animation-lab/ai-candidates.js):
каждый вариант — звук из списка вкладки «Звуки» (не финал), имя файла как надо, файл отдаётся по /lab/."""
import json
import re
from pathlib import Path

from common import client, ok, A  # noqa: F401  (common готовит временную базу до импорта app)

ROOT = Path(__file__).resolve().parent.parent
LAB = ROOT / "animation-lab"
js = (LAB / "ai-candidates.js").read_text(encoding="utf-8")
ok("new URL('ai-sounds/', document.currentScript.src)" in js, "файлы ищутся рядом со скриптом лаборатории")
m = re.search(r"var CAND = (\{\}|\{.*?\n  \});", js, re.S)
ok(m is not None, "в скрипте есть список вариантов")
cand = json.loads(m.group(1))
line = [l for l in (LAB / "sounds.js").read_text(encoding="utf-8").splitlines() if l.startswith("const groups = ")][0]
known = {k for _t, items, *_intro in json.loads(line[len("const groups = "):].rstrip(";")) for k, _n in items}
ok(all(k in known and not k.startswith("fin-") for k in cand), "варианты — только у звуков вкладки, финалы — отдельно")
files = [f for v in cand.values() for f, _db in v]
ok(all(re.fullmatch(r"[a-z0-9-]+/(moss|sa3|jingle|motif|mix|sync|redo|fresh|synth|eleven)-\d+", f) and f.split("/")[0] in cand for f in files), "имена файлов вида hit/moss-1")
# где выбор сделан («done» в sounds.js), невыбранные записи уходят в archive/sounds-old: остаются только копии играющих
picks = (ROOT / "static" / "fx-picks.js").read_text(encoding="utf-8")
table = re.sub(r"//[^\n]*", "", picks[picks.index("var FILES = {"):picks.index("var HITS")])
playing = {m.group(1): len(re.findall(r"\['[a-z0-9-]+',", m.group(2)))
           for m in re.finditer(r"'?([a-z0-9-]+)'?:\s*(\[\[.*?\]\]|\['[^\[\]]*\])", table, re.S)}
opened = set(re.findall(r"'([a-z-]+)'", re.search(r"const OPEN = new Set\(\[(.*?)\]\)", (LAB / "sounds.js").read_text(encoding="utf-8")).group(1)))
spare = sorted(k for k, v in cand.items() if k in playing and k not in opened and len(v) > playing[k])
ok(len(playing) >= 80 and not spare, "у выбранных звуков в лаборатории нет лишних записей" + (": перенести в archive/sounds-old — " + ", ".join(spare) if spare else ""))
ok(all(-30 <= db <= 6 for v in cand.values() for _f, db in v), "громкость вариантов в разумных пределах")

for page in ("sounds.html", "index.html", "whats-new.html"):
    ok("ai-candidates.js" in (LAB / page).read_text(encoding="utf-8"), "лаборатория %s подключает варианты" % page)

c = client("lab-ai", admin=True)
r = c.get("/lab/ai-candidates.js"); ok(r.status_code == 200, "скрипт вариантов: %s" % r.status_code); r.close()
# вкладка «Что нового»: страница отдаётся; звуки групп «послушать и выбрать» (до «Уже на сайте») действительно имеют новые варианты
r = c.get("/lab/whats-new.html"); ok(r.status_code == 200 and "whats-new.js" in r.get_data(as_text=True), "вкладка «Что нового» отдаётся"); r.close()
wn = (LAB / "whats-new.js").read_text(encoding="utf-8")
wn = wn[wn.index("window.LAB_GROUPS = ["):]
cut = wn.index("Уже на сайте")
first = re.findall(r"\['([a-z0-9-]+)', '[^']*', '(?!Просили:)", wn[:cut])   # «Просили: … Сделано: …» — новые анимации, не выбор звука
fin_js = (LAB / "fin-candidates.js").read_text(encoding="utf-8")
# обычные удары лежат в static/sounds/hit, их записи — версии самого звука (take-N), а не файлы лаборатории
ok(first and all(k.startswith("dmg-") and "'%s': [[" % k in picks or any(re.search(r"/(fresh|synth|eleven)-", f) for f, _db in cand.get(k, [])) or (k.startswith("fin-") and (k + "/fresh-1" in fin_js or k + "/eleven-1" in fin_js)) for k in first),
   "«Что нового»: у каждого звука для выбора есть новые варианты")
site = re.findall(r"\['([a-z0-9-]+)', '", wn[cut:])
picks = (ROOT / "static" / "fx-picks.js").read_text(encoding="utf-8")
ok(len(site) >= 2 and all(("'%s': [" % k in picks or "%s: [" % k in picks or k == "level-flag") for k in site), "«Что нового»: звуки из групп «уже на сайте» действительно стоят в наборе сайта")
ok("whats-new.html" in (LAB / "chrome.js").read_text(encoding="utf-8"), "вкладка есть в шапке лаборатории")
for f in files:
    r = c.get("/lab/ai-sounds/" + f + ".mp3")
    ok(r.status_code == 200 and r.mimetype == "audio/mpeg" and len(r.get_data()) > 500, "файл %s отдаётся: %s %s" % (f, r.status_code, r.mimetype))
    r.close()
print("ok: %d вариантов у %d звуков отдаются по /lab/" % (len(files), len(cand)))
print("ALL OK")
