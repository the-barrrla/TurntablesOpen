"""Раздел 23: числа у заклинаний (1.1) — разбор из текста карточек, проверка Мастером, подсказка в карточке и форме."""
import json

from common import *
import seed  # noqa: F401

from turntables import spell_numbers as N

A_ = N.AUTO
fb = A_["fireball"]
ok(fb["save"] == "dex" and fb["half"] and fb["dmg"] == "8к6" and fb["dt"] == "fire" and fb["up"] == "1к6" and fb["shape"] == "sphere" and fb["ft"] == 20,
   "«Огненный шар»: спасбросок ЛОВ, 8к6 огнём, половина при успехе, +1к6 за круг, сфера 20 фт.")
ok(A_["fire-bolt"]["atk"] == "ranged" and A_["fire-bolt"]["cantrip"] and A_["fire-bolt"]["dmg"] == "1к10", "«Огненный снаряд»: дальнобойная атака, заговор растёт")
ok(A_["inflict-wounds"]["atk"] == "melee" and A_["inflict-wounds"]["dt"] == "necrotic", "«Нанесение ран»: рукопашная атака, некротическая энергия")
ok(A_["cure-wounds"]["heal"] == "1к8+мод" and A_["cure-wounds"]["up"] == "1к8" and not A_["cure-wounds"]["dmg"], "«Лечение ран»: 1к8 + модификатор, +1к8 за круг")
ok(A_["hold-person"]["save"] == "wis" and A_["hold-person"]["cond"] == "paralyzed", "«Удержание личности»: спасбросок МДР, паралич")
ok(A_["burning-hands"]["shape"] == "cone" and A_["burning-hands"]["ft"] == 15 and A_["lightning-bolt"]["shape"] == "line", "области: конус и линия")
ok(N.dice_at(fb, 3, 5)["dmg"] == "10к6" and N.dice_at(A_["fire-bolt"], 0, None, 11)["dmg"] == "3к10" and N.dice_at(A_["cure-wounds"], 1, 3)["heal"] == "3к8+мод",
   "кости с ячейкой выше и по уровню заговора")
ok(N.line(fb, 3, 15) == "Спасбросок ЛОВ · Сл 15 · 8к6 огнём · половина при успехе · сфера 20 фт. · +1к6 за круг выше", "строка чисел в карточке")
ok(sum(1 for n in A_.values() if N.has_numbers(n)) >= 300, "числа найдены у большинства заклинаний с уроном, лечением, спасброском или состоянием")
c = N.clean({"atk": "", "save": "dex", "half": "1", "dmg": "8 к6", "dt": "огонь", "up": "1d6", "shape": "sphere", "ft": "20", "cond": "nope"})
ok(c["dmg"] == "8к6" and c["dt"] == "fire" and c["up"] == "1к6" and c["cond"] == "" and c["half"], "форма Мастера: кости «8 к6» и «1d6» понимаются, мусор — нет")

gm, pl = client("gm", admin=True, create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
d = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
d.update({"level": 5, "spell_ids": ["fireball", "fire-bolt", "magic-missile"], "prepared_ids": ["fireball", "magic-missile"]})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))

html = gm.get("/spells/numbers").get_data(as_text=True)
ok("Огненный шар" in html and "✓ Проверено" in html and "Числа не проверены" in html, "страница Мастера: фильтр «Числа не проверены» и кнопка «✓ Проверено»")
ok(pl.get("/spells/numbers").status_code in (302, 403), "страница чисел — только Мастеру")
html = pl.get("/spell/fireball").get_data(as_text=True)
ok("Числа ещё не заданы" in html and "8к6" not in html.split('id="nums"')[1].split("</section>")[0], "игроку непроверенные числа не показываются")
ok("не проверено" in gm.get("/spell/fireball").get_data(as_text=True), "у Мастера на странице заклинания — «не проверено» и числа для сверки")
r = gm.post("/spell/fireball/numbers", data={"csrf_token": gm.t, "action": "check", "next": "/spells/numbers"})
ok(r.status_code == 302 and q("SELECT checked FROM spell_numbers WHERE spell_id='fireball'")[0]["checked"] == 1, "«✓ Проверено» сохраняет числа")
html = pl.get("/spell/fireball").get_data(as_text=True)
ok("Спасбросок ЛОВ · Сл" in html and "8к6 огнём" in html and "Элара" in html, "игрок видит строку чисел с Сл из своего листа")
ok(">Огненный шар</a>" not in gm.get("/spells/numbers").get_data(as_text=True), "проверенное уходит из фильтра «не проверены»")
ok(">Огненный шар</a>" in gm.get("/spells/numbers?f=ok").get_data(as_text=True), "…и есть в «Проверены»")
gm.post("/spell/magic-missile/numbers", data={"csrf_token": gm.t, "action": "save", "dmg": "3к4", "dt": "силовое поле", "up": "1к4"})
mm = json.loads(q("SELECT data FROM spell_numbers WHERE spell_id='magic-missile'")[0]["data"])
ok(mm["dmg"] == "3к4" and mm["up"] == "1к4" and mm["dt"] == "force", "Мастер исправил числа «Волшебной стрелы» — сразу проверены")
gm.post("/spell/magic-missile/numbers", data={"csrf_token": gm.t, "action": "reset"})
ok(not q("SELECT 1 FROM spell_numbers WHERE spell_id='magic-missile'"), "«сбросить к тексту» — снова не проверено")

# форма «⚡ Действие»: проверенные числа приходят в форму, непроверенные — нет
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
html = gm.get(f"/campaign/{cid}/action?actor=pc:{elara}").get_data(as_text=True)
spells = json.loads(html.split("SP = ", 1)[1].split(";\n", 1)[0])
by = {s["id"]: s for s in spells}
ok(by["fireball"]["nums"]["dmg"] == "8к6" and by["fire-bolt"]["nums"] is None, "в форме: у «Огненного шара» числа есть, у непроверенного «Огненного снаряда» — нет")
ok("spell-nums-hint" in html and "applyNums" in html, "форма подсказывает кости и заполняет вид урона")
print("ALL OK")
