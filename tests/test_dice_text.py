"""Кости в текстах: запись «1к6 + 2» в справочных текстах — кнопка, открывающая заполненное окно броска.

Разбор записи и слов вокруг неё — static/dice-text.js, проверяется в Node (tests/dice_text.cjs) на примерах и на всех
текстах бестиария. Здесь — что скрипт подключён на страницах сайта (и не подключён на телевизоре), что справочные
тексты лежат в контейнерах, которые он размечает, и что сервер для этой функции не менялся: сайт кости не бросает."""
import json
import os
import pathlib
import re
import subprocess

import seed
from common import A, client, ok, q

HERE = pathlib.Path(__file__).parent
STATIC = HERE.parent / "static"
DICE = re.compile(r"\d\s?[кd]\d")
passed = 0


def check(cond, msg):
    global passed
    ok(cond, msg)
    passed += 1


# 1. разбор — в Node, на настоящих текстах бестиария
with A.app.app_context():
    db = A.get_db()
    lines = []
    for m in A.bestiary.SRD:
        sb = A.bestiary.statblock(m)
        for part in ("traits", "actions", "bonus", "reactions", "legendary"):
            lines += [f["l"] for f in sb.get(part) or [] if f.get("l")] + [f["d"] for f in sb.get(part) or [] if f.get("d")]
check(len(lines) > 500, "тексты бестиария собраны для проверки разбора")
dump = HERE / "dice_lines.json"
dump.write_text(json.dumps(lines, ensure_ascii=False), encoding="utf-8")
try:
    r = subprocess.run(["node", str(HERE / "dice_text.cjs")], capture_output=True, text=True, encoding="utf-8")
finally:
    os.remove(dump)
print(r.stdout.strip())
check(r.returncode == 0, "разбор записей костей (Node): " + (r.stderr.strip().splitlines() or ["ок"])[-1][:300])

# 2. подключение: на страницах сайта есть, на телевизоре — нет
gm, pl2 = seed.gm, client("pl2")
elara = q("SELECT id FROM characters WHERE name = 'Элара'")[0]["id"]


def page(c, url, code=200):
    r = c.get(url)
    ok(r.status_code == code, "%s → %s" % (url, r.status_code))
    return r.get_data(as_text=True)


def linked(html):
    return bool(re.search(r"<script src=\"[^\"]*dice-text\.js[^\"]*\" defer>", html)) and bool(re.search(r"<link rel=\"stylesheet\" href=\"[^\"]*dice-text\.css", html))


spell = page(pl2, "/spell/fireball")
check(linked(spell), "страница заклинания: скрипт и стили подключены")
desc = re.search(r'<div class="en-desc pre"[^>]*>(.*?)</div>', spell, re.S)
check(desc and DICE.search(desc.group(1)), "описание заклинания с костями лежит в .en-desc — его размечает скрипт")

ref = page(pl2, "/ref/spells/fireball")
check(linked(ref), "справочник: скрипт и стили подключены")
check(re.search(r'class="en-desc pre ref-text"[^>]*>[^<]*\d\s?к\d', ref), "запись справочника с костями — в .ref-text")
frag = page(pl2, "/ref/spells/fireball?frag=1")
check('class="ref-rec' in frag and DICE.search(frag), "подгружаемая запись справочника — .ref-rec с костями (размечается при вставке)")
cls = page(pl2, "/ref/classes/fighter")
check(re.search(r'<div class="rt ref-text"[^>]*>(?:(?!</details>).)*\d\s?к\d', cls, re.S), "умения класса в справочнике — в .rt.ref-text")

best = page(gm, "/bestiary/m/srd:aboleth")
check(linked(best), "бестиарий: скрипт и стили подключены")
check(re.search(r'<article class="statblock">.*<span class="sb-line">[^<]*\d\s?к\d', best, re.S), "статблок: действия с костями — в .statblock .sb-line")
sb = page(gm, "/bestiary/m/srd:aboleth?frag=1")
check('<article class="statblock">' in sb and "dice-text" not in sb, "статблок для окна в бою — тот же .statblock (размечает страница, куда он вставлен)")

# ширма: окно броска называется по подразделу или карточке ловушки — разметка, по которой скрипт берёт имя
fall = page(gm, "/ref/rules/environment?frag=1")
check(re.search(r'<article class="ref-rec ref-rec-rules"', fall) and re.search(r'<section class="ref-part"[^>]*>\s*<p class="rt-h">Падение', fall), "ширма: название подраздела — первым в .ref-part")
check(re.search(r'<div class="ref-card trp-card[^"]*">\s*<p class="ref-card-h"><b>', page(gm, "/ref/rules/traps?frag=1")), "ширма: имя ловушки — в .trp-card .ref-card-h b")

torin = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
sheet = page(client("pl"), "/character/%d" % torin)
check(linked(sheet), "лист героя: скрипт и стили подключены")
check(re.search(r'<p class="feat-brief small"><span[^>]*>[^<]*\d\s?к\d', sheet), "лист героя: краткое описание умения с костями — в .feat-brief")
check(re.search(r'<details class="feat-full">\s*<summary>[^<]*</summary>\s*<div class="rt small">', sheet), "лист героя: полное описание умения — в .rt")
check(re.search(r'id="chk-%d"' % torin, sheet) and re.search(r"cid: %d\b" % seed.cid, sheet), "лист героя: известны герой и кампания — можно открыть «Действие»")

act = page(gm, "/campaign/%d/action?actor=pc:%d" % (seed.cid, elara))
check(linked(act), "«Действие»: скрипт и стили подключены")
for field in ('id="amount"', 'id="dtype"', 'id="desc"', 'name="effect"', 'name="type"'):
    check(field in act, "«Действие»: поле %s на месте — в него вписывается итог" % field)

x_tv = page(gm, "/tv")
check("dice-text" not in x_tv, "на телевизоре скрипт не подключён: там нечего нажимать")

# 3. стили на общих токенах, движение уважает «уменьшить движение»
css = (STATIC / "dice-text.css").read_text(encoding="utf-8")
check("prefers-reduced-motion" in css and ".fx-reduced" in css, "переход подсветки выключается при «уменьшить движение»")
check(not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", css), "в стилях нет своих цветов — только переменные темы")

# 4. сайт не бросает: в скрипте нет генератора случайных чисел, сервер не получил новых адресов
js = (STATIC / "dice-text.js").read_text(encoding="utf-8")
check("Math.random" not in js and "getRandomValues" not in js, "скрипт не бросает кости сам")
check("fetch(" not in js and "XMLHttpRequest" not in js, "скрипт ничего не отправляет на сервер: итог уходит только через форму «Действие»")
rules = [str(r) for r in A.app.url_map.iter_rules()]
check(not [r for r in rules if "dice" in r and "dice-note" in r], "новых адресов для записи бросков нет")

print("проверок: %d" % passed)
print("ALL OK")
