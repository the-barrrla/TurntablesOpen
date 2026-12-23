"""Новый набор звуков (выбор Мастера 10.12.2026): файлы на месте, подключены на сайте, телевизоре и в лаборатории,
набор «Новые / Старые» выбирается во вкладке «Звуки» лаборатории."""
import re
from pathlib import Path
from common import *
import seed  # noqa: F401

ROOT = Path(__file__).resolve().parent.parent
picks = (ROOT / "static" / "fx-picks.js").read_text(encoding="utf-8")
names = set(re.findall(r"\['([a-z0-9-]+)', -?[\d.]+[,\]]", picks))
ok(len(names) >= 40, "в наборе больше 40 файлов")
missing = [n for n in names if not (ROOT / "static" / "sounds" / (n + ".mp3")).is_file()]
ok(not missing, "все файлы набора лежат в static/sounds" + (": нет " + ", ".join(missing) if missing else ""))
# заменённые записи в репозитории не держим: они уходят в archive/sounds-old (вне git)
extra = sorted(p.stem for p in (ROOT / "static" / "sounds").glob("*.mp3") if p.stem not in names)
ok(not extra, "в static/sounds нет записей, которые сайт не играет" + (": перенести в archive/sounds-old — " + ", ".join(extra) if extra else ""))
credits = (ROOT / "static" / "AUDIO_CREDITS.md").read_text(encoding="utf-8")
ok(all("`sounds/%s.mp3`" % n in credits for n in names), "у каждого файла записан источник в AUDIO_CREDITS.md")

# обычные удары: записи в static/sounds/hit, у каждой записи свой удар
hits = set(re.findall(r"\['hit/([a-z0-9-]+)', -?[\d.]+\]", picks))
have = {p.stem for p in (ROOT / "static" / "sounds" / "hit").glob("*.mp3")}
ok(len(hits) >= 200 and hits == have, "записи ударов: все на месте, лишних нет" + (": " + ", ".join(sorted(hits ^ have)) if hits != have else ""))
ok("`sounds/hit/*.mp3`" in credits, "источник записей ударов записан")
sounds = set(re.findall(r"'(dmg-[a-z0-9-]+)': \[\[\['hit/", picks))
used = set()
for f in ("fx-melee.js", "fx-ranged.js", "fx-magic.js", "fx-spells.js", "fx-env.js"):
    used |= set(re.findall(r"(?:sound|snd): '(dmg-[a-z0-9-]*[a-z0-9])'(?! *\+)", (ROOT / "static" / f).read_text(encoding="utf-8")))
used |= {"dmg-sp-" + s for s in re.findall(r"'([a-z-]+)': \{m: '", (ROOT / "static" / "fx-spells.js").read_text(encoding="utf-8"))}
used -= {"dmg-sp-divine-smite"}          # кара — свой файл, выбор Мастера 12.12.2026
files = set(re.findall(r"'(dmg-[a-z0-9-]+)': \['", picks))          # выстрелы — отдельными файлами (eleven_guns.py)
used -= files
ok(len(used) > 100 and not used - sounds, "у каждого ролика удара есть запись" + (": нет " + ", ".join(sorted(used - sounds)) if used - sounds else ""))

for tpl in ("base.html", "tv.html"):
    html = (ROOT / "templates" / tpl).read_text(encoding="utf-8")
    ok(0 < html.find("fx-moments.js") < html.find("fx-picks.js"), tpl + ": набор подключён после всех звуков анимаций")
lab = (ROOT / "animation-lab" / "sounds.html").read_text(encoding="utf-8")
ok(lab.find("fx-final.js") < lab.find("fx-picks.js") < lab.find("sounds.js"), "лаборатория, «Звуки»: набор подключён до вкладки")
ok("fx-picks.js" in (ROOT / "animation-lab" / "index.html").read_text(encoding="utf-8"), "лаборатория, «Анимации»: тоже")

fx = (ROOT / "static" / "fx.js").read_text(encoding="utf-8")
ok("FX.soundSet" in fx and "'sound-set'" in fx and "'sound-pick:'" in fx, "fx.js: набор и выбор версии хранятся на устройстве")
tab = (ROOT / "animation-lab" / "sounds.js").read_text(encoding="utf-8")
ok('data-set="new">Новые' in tab and 'data-set="old">Старые' in tab and "FX.setSoundSet" in tab, "во вкладке «Звуки» — переключатель «Новые / Старые»")

gm = client("gm", admin=True, create=False)
r = gm.get("/lab/sounds.html")
ok(r.status_code == 200 and "fx-picks.js" in r.get_data(as_text=True), "вкладка «Звуки» открывается и подключает набор")
r.close()
r = gm.get("/static/sounds/beckon.mp3")
ok(r.status_code == 200 and len(r.data) > 1000, "файл звука отдаётся сайтом")
r.close()
print("ALL OK")
