"""Своему врагу — подсказки полей и калькулятор опасности (ПО).

Расчёт по «Руководству Мастера» — static/mon-cr.js, проверяется в Node (tests/mon_cr.cjs) на примерах и на всех
существах бестиария: ПО, посчитанная по их хитам, КД и действиям, должна в основном совпадать с напечатанной.
Здесь — что форма подключает подсказки и калькулятор, что списки подсказок собраны (урон, состояния, доспехи
с КД, навыки с характеристиками, языки), и что сервер чистит хвостовые запятые после выбора нескольких значений.
Поведение в настоящем браузере — tests/browser_bestiary_form.py (запускается отдельно)."""
import json
import pathlib
import re
import subprocess

from common import *
import seed  # noqa: F401  (Мастер gm, игрок pl)

HERE = pathlib.Path(__file__).parent
STATIC = HERE.parent / "static"
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)

# 1. расчёт — в Node, на всех существах бестиария
forms = [dict(A.bestiary.form_values(m), from_book="env" in m) for m in A.bestiary.SRD]      # из turntables/monster_books
dump = HERE / "mon_cr_srd.json"
dump.write_text(json.dumps(forms, ensure_ascii=False), encoding="utf-8")
try:
    r = subprocess.run(["node", str(HERE / "mon_cr.cjs"), str(dump)], capture_output=True, text=True, encoding="utf-8")
finally:
    dump.unlink()
print(r.stdout.strip())
ok(r.returncode == 0, "калькулятор опасности (Node): " + (r.stderr.strip().splitlines() or ["ок"])[-1][:300])

# 2. форма: подсказки и калькулятор подключены
h = gm.get("/bestiary/new?from=srd:goblin").get_data(as_text=True)
ok(re.search(r'<script src="[^"]*mon-cr\.js[^"]*" defer>', h) and re.search(r'<script src="[^"]*mon-form\.js[^"]*" defer>', h),
   "форма подключает расчёт и связку со страницей")
m = re.search(r'<script type="application/json" id="mon-suggest">(.*?)</script>', h, re.S)
ok(m, "списки подсказок лежат на странице")
H = json.loads(m.group(1))
for field, kind in (("type", "type"), ("align", "align"), ("ac_note", "armor"), ("hd", "hd"), ("speed", "speed"),
                    ("saves", "saves"), ("skills", "skills"), ("res", "dmg"), ("imm", "dmg"), ("vuln", "dmg"),
                    ("cimm", "cond"), ("cr", "cr"), ("senses", "senses"), ("langs", "langs")):
    ok(re.search(r'<input name="%s"[^>]*data-suggest-list="mon-suggest" data-suggest="%s"' % (field, kind), h),
       f"поле «{field}» — с подсказками «{kind}»")
for field in ("ac_note", "speed", "saves", "skills", "res", "cimm", "senses", "langs"):
    ok(re.search(r'<input name="%s"[^>]*data-suggest-multi' % field, h), f"«{field}» — несколько значений через запятую")
ok(re.search(r'<input name="(?:type|cr)"[^>]*autocomplete="off"', h), "подсказки браузера не мешают своим")
ok("data-crcalc" in h and "data-cr-set" in h and "data-cr-dpr" in h, "калькулятор опасности — в форме, с кнопкой «Поставить»")
ok(not re.search(r'<input[^>]*name="[^"]*"[^>]*data-cr-', h), "числа калькулятора не уходят с формой")
for field, keys in (("traits", ("magic", "legres", "pack", "regen")), ("actions", ("multi", "melee", "ranged", "area")),
                    ("reactions", ("parry",)), ("legendary", ("detect", "attack", "move"))):
    part = re.search(r'data-tpl-for="%s">(.*?)</div>\s*</details>' % field, h, re.S)
    ok(part and all(f'data-tpl="{k}"' in part.group(1) for k in keys), f"«+ заготовка» у поля «{field}»: " + ", ".join(keys))

# 3. списки подсказок
dmg = {o["v"]: o for o in H["dmg"]}
ok({"огонь", "холод", "яд", "некротическая энергия", "дробящий"} <= set(dmg), "виды урона — словами бестиария")
nm = [o for o in H["dmg"] if "немагических" in o["v"]]
ok(nm and all(o.get("sep") == "; " for o in nm), "физический урон от немагических атак отделяется «;», как в бестиарии")
ok(any(o["v"] == "отравление" or o["v"].startswith("отравлен") for o in H["cond"]), "состояния — в иммунитетах к состояниям")
arm = {o["v"]: o for o in H["armor"]}
ok(arm.get("кольчуга", {}).get("ac") == 16 and arm["кольчуга"]["dex"] is False and arm.get("щит", {}).get("shield"),
   "доспехи с КД и Ловкостью: кольчуга 16 без Ловкости, щит отдельно")
ok(len(H["skills_ab"]) == 18 and ["Скрытность", 1] in H["skills_ab"], "навыки с характеристиками: Скрытность — ЛОВ")
ok(any(o["v"] == "Общий" for o in H["langs"]) and any(o["v"].startswith("телепатия") for o in H["langs"]), "языки — из справочника и телепатия")
ok(any(o["v"] == "законно-злой" and o.get("a") == ["ЗЗ"] for o in H["align"]), "мировоззрение по сокращению «ЗЗ»")
ok(H["type"][0]["v"] and any(o["v"] == "гуманоид" for o in H["type"]), "типы существ")

# 4. сервер чистит хвосты после выбора нескольких значений
r = gm.post("/bestiary/new", data={"csrf_token": gm.t, "name": "Проверка подсказок", "hp": "7", "ac": "13",
                                    "res": "огонь, ", "imm": "яд;", "cimm": "отравление, ", "langs": "Общий, ",
                                    "senses": "тёмное зрение 60 фт., ", "speed": "30 фт., ", "ac_note": "щит, "})
ok(r.status_code == 302, "свой враг сохранён")
d = json.loads(q("SELECT data FROM monsters WHERE name = 'Проверка подсказок'")[0]["data"])
ok(A.bestiary.form_values(d)["res"] == "огонь" and A.bestiary.form_values(d)["imm"] == "яд" and d["langs"] == "Общий"
   and d["senses"] == "тёмное зрение 60 фт." and d["speed"] == "30 фт." and d["ac_note"] == "щит",
   "хвостовые «, » и «;» убраны: " + json.dumps({k: d.get(k) for k in ("res", "imm", "cimm", "langs", "senses", "speed", "ac_note")}, ensure_ascii=False))
ok(pl.get("/bestiary/new").status_code in (302, 403), "игроку форма своего врага недоступна")

# 5. стили — на токенах темы, без своих цветов
css = (STATIC / "screens.css").read_text(encoding="utf-8")
block = css[css.index("/* Калькулятор опасности своего врага"):css.index("/* ---------- SVG-иконки")]
ok(".mcalc" in block and ".mon-tpl" in block and not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", block), "стили калькулятора — переменные темы")
js = (STATIC / "mon-form.js").read_text(encoding="utf-8") + (STATIC / "mon-cr.js").read_text(encoding="utf-8")
ok("fetch(" not in js and "XMLHttpRequest" not in js, "калькулятор считает на странице, сервер не спрашивает")
print("ALL OK")
