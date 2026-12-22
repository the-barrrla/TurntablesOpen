"""Анимации урона по виду удара: степени, критический, сопротивление, иммунитет, реестр роликов (Node.js, без базы)."""
import pathlib
import subprocess

import json
import os
import sys
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from turntables import fx_hits

# список окружения берётся с сервера — JS-проверка убеждается, что у каждого пункта есть ролик
ids = pathlib.Path(__file__).with_name("env_ids.json")
ids.write_text(json.dumps([e[0] for e in fx_hits.ENV]), encoding="utf-8")
try:
    subprocess.run(["node", str(pathlib.Path(__file__).with_name("fx_damage.cjs"))], check=True)
finally:
    os.remove(ids)

# каталог финальных анимаций добивания: у всего оружия, заклинаний с роликами, окружения и типов урона есть свой финал
import re
root = pathlib.Path(__file__).parent.parent / "static"
fin = (root / "fx-finales.js").read_text(encoding="utf-8")
have = set(re.findall(r"'([a-z]:[a-z0-9-]+|type:[a-z]+)'\s*:", fin)) | set(re.findall(r"F\['([a-z]:[a-z0-9-]+)'\]", fin))
weapons = json.loads((root / "equipment.json").read_text(encoding="utf-8"))["weapons"]
missing = [w["id"] for w in weapons if w["id"] != "net" and "w:" + w["id"] not in have]
assert not missing, "нет финала у оружия: %s" % missing
spells = re.findall(r"'([a-z-]+)': \{m: '", (root / "fx-spells.js").read_text(encoding="utf-8"))
gone = [sp for sp in spells if "s:" + sp not in have]
assert not gone, "нет финала у заклинаний: %s" % gone
assert not [e[0] for e in fx_hits.ENV if "e:" + e[0] not in have], "нет финала у окружения"
assert not [t for t in fx_hits.MAGIC if "type:" + t not in have and t != "cold"], "нет финала у типа урона"
assert {"n:bite", "n:slam", "n:sting", "n:tentacle", "n:squeeze", "f:divine-smite", "f:sneak-attack"} <= have | {"w:breath"}, "нет финала у природного оружия или умений"

# рисованные линии: штрих пересчитывается под экран (FX.fitLines), иначе на растянутой карточке звезда, сетка и лучи обрываются на трети
fx = (root / "fx.js").read_text(encoding="utf-8")
assert "FX.fitLines = fitLines" in fx and "fitLines(layer)" in fx and "fitLines(el)" in fx, "линии роликов не подгоняются под экран"
assert "'chill-touch': {m: 'touch', t: 'necrotic', layer: 'cold'" in (root / "fx-spells.js").read_text(encoding="utf-8"), "леденящее прикосновение: урон некротикой, рисунок — холод"
# перерисованные финалы второй десятки подключены и на сайте, и на телевизоре, и в лаборатории — после каталога
two = (root / "fx-finales-2.js").read_text(encoding="utf-8")
for fam in ("holes", "explode", "blast", "crater", "cut", "ash", "shatter", "radiate", "wither", "melt"):
    assert "N.%s = function" % fam in two and "    %s: '" % fam in two, "нет нового финала или его описания: " + fam
# вид «Телевизор» у финалов добивания: экран в рамке — на стилях самого телевизора и с его строкой боя
page = lambda f: (root.parent / f).read_text(encoding="utf-8")
stage, body = page("animation-lab/tv-stage.html"), page("templates/_tv_body.html")
for part in ("tv-cb-row", "tv-ini", "tv-mini-wrap", "tv-cb-main", "tv-cb-hp", "tv-order", "tv-view-"):
    assert part in stage and part in body, "строка боя в лаборатории разошлась с телевизором: " + part
assert 'class="tv-html"' in stage and "'tv'" in stage and "tv-stage.html" in page("animation-lab/lab.js") and 'id="view-seg"' in page("animation-lab/index.html"), "нет вида «Телевизор»"
for page in ("templates/base.html", "templates/tv.html", "animation-lab/index.html"):
    html = (root.parent / page).read_text(encoding="utf-8")
    assert 0 < html.find("fx-finales.js") < html.find("fx-finales-2.js") < html.find("fx-final.js"), page + ": новые финалы не подключены"
# третья десятка перерисованных финалов (топоры, кнут, кирка, шквал и распад, подручное и дребезги, психика, призма, падение и утопление, кровотечение, дыхание)
three = (root / "fx-finales-3.js").read_text(encoding="utf-8")
for fam in ("chop", "strips", "rubble", "pixels", "glass", "crt", "rainbow", "sink", "bleed"):
    assert "N.%s = function" % fam in three and "NOTE.%s = '" % fam in three, "нет нового финала или его описания: " + fam
assert "N[key] = breathNext" in three, "дыхание чудовищ не перерисовано"
for page in ("templates/base.html", "templates/tv.html", "animation-lab/index.html", "animation-lab/whats-new.html", "animation-lab/sounds.html"):
    html = (root.parent / page).read_text(encoding="utf-8")
    assert 0 < html.find("fx-finales-2.js") < html.find("fx-finales-3.js"), page + ": третья десятка финалов не подключена"
    assert html.find("fx-final.js") < 0 or html.find("fx-finales-3.js") < html.find("fx-final.js"), page + ": финалы подключены после fx-final.js"
print("ALL OK")
