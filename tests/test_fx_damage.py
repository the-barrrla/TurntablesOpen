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
# у каждого семейства каталога — новая сцена и свой миг удара; подписи для лаборатории — animation-lab/fin-list.js, их сверяет test_fin_candidates (общие искры движка новым сценам не нужны)
FILES = {
    "fx-finales-3.js": "flense twin buckshot",
    "fx-finales-4.js": "cut chop strips pierce impale rubble squash launch claws",
    "fx-finales-5.js": "ash shatter charred storm blast melt wilt wither radiate implode crt hush",
    "fx-finales-6.js": "pixels glass bite squeeze drag sink explode crater holes rainbow bleed",
}
src = {f: (root / f).read_text(encoding="utf-8") for f in FILES}
for f, fams in FILES.items():
    for fam in fams.split():
        assert "N.%s = function" % fam in src[f], "нет нового финала: " + fam
        assert "own(N.%s, " % fam in src[f] or "N.%s.impactAt = " % fam in src[f], "не задан миг удара: " + fam
drawn = set(" ".join(FILES.values()).split())
assert not set(re.findall(r"fam\('([a-z]+)'", fin)) - drawn, "семейство без новой сцены: %s" % (set(re.findall(r"fam\('([a-z]+)'", fin)) - drawn)
# общий помощник, которым пользуется сцена, обязан быть определён: 23.12.2026 с удалённым файлом чуть не пропали дробовик и когти
allfx = {p.name: p.read_text(encoding="utf-8") for p in root.glob("fx*.js")}
known = set(re.findall(r"\bFX\.(fin\w+)\s*=[^=]", " ".join(allfx.values())))
for name, text in allfx.items():
    lost = set(re.findall(r"\bFX\.(fin\w+)\s*\(", text)) - known - {"finish"}
    assert not lost, "%s зовёт то, чего больше нет: %s" % (name, sorted(lost))
kitdef = re.search(r"FX\.FINKIT = \{(.*?)\};", src["fx-finales-4.js"], re.S).group(1)
for f in ("fx-finales-5.js", "fx-finales-6.js"):
    lost = set(re.findall(r"\bK\.(\w+)", src[f])) - set(re.findall(r"(\w+):", kitdef)) - set(re.findall(r"\bFX\.FINKIT\.(\w+) = ", src["fx-finales-5.js"]))
    assert not lost, "%s берёт из набора то, чего в нём нет: %s" % (f, sorted(lost))
six = src["fx-finales-6.js"]
assert "N[key] = breathe" in six and "FX.finalRun(c, F['type:' + t]" in six, "дыхание чудовищ не переходит в финал своего вида урона"
# вид «Телевизор» у финалов добивания: экран в рамке — на стилях самого телевизора и с его строкой боя
page = lambda f: (root.parent / f).read_text(encoding="utf-8")
stage, body = page("animation-lab/tv-stage.html"), page("templates/_tv_body.html")
for part in ("tv-cb-row", "tv-ini", "tv-mini-wrap", "tv-cb-main", "tv-cb-hp", "tv-order", "tv-view-"):
    assert part in stage and part in body, "строка боя в лаборатории разошлась с телевизором: " + part
assert 'class="tv-html"' in stage and "'tv'" in stage and "tv-stage.html" in page("animation-lab/lab.js") and 'id="view-seg"' in page("animation-lab/index.html"), "нет вида «Телевизор»"
# разделочные когти, двухклинковый скимитар и дробовик — свои финалы; дробовик — один залп: ни задержки между дробинами, ни второй волны попаданий
for key, name in (("flensing-claws", "flense"), ("double-bladed-scimitar", "twin"), ("shotgun", "buckshot")):
    assert "'w:%s': %s(" % (key, name) in fin, "не свой финал: " + key
three = src["fx-finales-3.js"]
shot = three.split("N.buckshot = function")[1].split("N.buckshot.impactAt")[0]
assert "gap" not in shot and shot.count("c.sound(") == 1, "дробовик снова бьёт очередью"
# пять разрезов вихря стоят на тех же мигах, что пять ударов в звуке
twin = three.split("N.twin = function")[1].split("N.twin.impactAt")[0]
mix =.read_text(encoding="utf-8")
assert "n = 5, D = .665" in twin and "D * (i + .5) / (n + .5)" in twin and ".665 * (i + .5) / 5.5 for i in range(5)" in mix, "звук вихря разошёлся с разрезами"
# «Распад» и винтовка на антиматерии — разные сцены: зелёный луч уносит строку вверх, антиматерия втягивает её в чёрную сферу
assert "o.acc ? annihilate(c, o) : disintegrate(c, o)" in six and "hole3(" in six.split("function annihilate")[1].split("\n  }\n")[0], "у антиматерии пропала своя сцена"
for key, color in (("w:antimatter-rifle", "#8f6bff"), ("s:disintegrate", "#7dff9a")):
    assert "'%s': pixels({color: '%s'" % (key, color) in (root / "fx-finales.js").read_text(encoding="utf-8"), "не тот цвет финала: " + key
assert "acc: ['#a58aff'" in (root / "fx-finales.js").read_text(encoding="utf-8") and "recipe.opts.acc" in (root / "fx-finish.js").read_text(encoding="utf-8"), "вспышка удара винтовки зелёная, как у «Распада»"
# все файлы финалов подключены по порядку: каталог, сцены, потом fx-final.js; рисунки снарядов — раньше сцен, иначе стрелы не видно
for page in ("templates/base.html", "templates/tv.html", "animation-lab/index.html", "animation-lab/whats-new.html", "animation-lab/sounds.html", "animation-lab/tv-stage.html"):
    html = (root.parent / page).read_text(encoding="utf-8")
    at = [html.find(n) for n in ("fx-strike", "fx-ranged", "fx-finales-3", "fx-finales-4", "fx-finales-5", "fx-finales-6")]
    assert -1 not in at and at == sorted(at), page + ": финалы подключены не все или не по порядку"
    assert html.find("fx-final.js") < 0 or at[-1] < html.find("fx-final.js"), page + ": финалы подключены после fx-final.js"
print("ALL OK")
